"""Accounts, sessions, and keeping reports private to their owner."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from db.engine import SessionLocal
from db.tables import User, UserSession
from medpat import auth

PATIENT = {"age": 50, "sex": "female"}
PASSWORD = "correct horse"


@pytest.fixture
def visitor(main):
    return TestClient(main.app)


@pytest.fixture(autouse=True)
def forget_failed_sign_ins(monkeypatch):
    monkeypatch.setattr(auth, "failed_sign_ins", auth.FailedSignIns())


def register(client, email, password=PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def requests_for(report_id):
    """Every request that involves a report."""
    return [
        ("GET", f"/reports/{report_id}", {}),
        ("DELETE", f"/reports/{report_id}", {}),
        ("GET", f"/reports/{report_id}/labs", {}),
        ("POST", f"/reports/{report_id}/predict", {"json": PATIENT}),
        ("POST", "/questions", {"json": {"report_id": report_id, "question": "?"}}),
    ]


def upload(client):
    return client.post("/reports", files={"file": ("r.txt", b"Hemoglobin 14")})


def test_visitors_cannot_use_reports(client, visitor):
    report_id = upload(client).json()["report_id"]

    assert upload(visitor).status_code == 401
    assert visitor.get("/reports").status_code == 401
    for method, url, extra in requests_for(report_id):
        assert visitor.request(method, url, **extra).status_code == 401


def test_every_other_endpoint_is_meant_to_be_public(main):
    """A new endpoint must either need sign-in or be added here on purpose."""
    def needs_user(dependant):
        return dependant.call is auth.current_user or any(
            needs_user(child) for child in dependant.dependencies
        )

    public = {
        path
        for route in all_routes(main.app)
        if (path := route.path) and not needs_user(route.dependant)
    }
    assert public == {
        "/health", "/auth/register", "/auth/login", "/auth/logout", "/auth/me",
    }


def all_routes(app):
    from fastapi.routing import APIRoute
    return [route for route in app.routes if isinstance(route, APIRoute)]


def test_another_users_report_looks_missing(new_client):
    owner, other = new_client(), new_client()
    report_id = upload(owner).json()["report_id"]
    missing_id = "00000000-0000-0000-0000-000000000000"

    for real, missing in zip(requests_for(report_id), requests_for(missing_id)):
        responses = [
            other.request(method, url, **extra)
            for method, url, extra in (real, missing)
        ]
        assert [r.status_code for r in responses] == [404, 404]
        assert responses[0].json() == responses[1].json()

    # The owner gets past the ownership check, to the missing OpenAI key
    method, url, extra = requests_for(report_id)[-1]
    assert "OPENAI_API_KEY" in owner.request(method, url, **extra).json()["detail"]


def test_reports_from_before_accounts_belong_to_nobody(client, main):
    report = main.report_repository.save(None, "old.txt", "Hemoglobin 14")
    for method, url, extra in requests_for(report.report_id):
        assert client.request(method, url, **extra).status_code == 404


def test_sign_in_and_out(visitor, main):
    assert visitor.get("/auth/me").json() is None

    response = register(visitor, " Asha@Example.com ")
    assert response.status_code == 201
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert visitor.get("/auth/me").json() == {"email": "asha@example.com"}

    token = visitor.cookies[auth.COOKIE_NAME]
    assert visitor.post("/auth/logout").status_code == 204
    assert visitor.get("/auth/me").json() is None

    # A copy of the old cookie no longer works
    thief = TestClient(main.app, cookies={auth.COOKIE_NAME: token})
    assert thief.get("/auth/me").json() is None

    assert login(visitor, "ASHA@example.com").status_code == 200
    assert upload(visitor).status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(visitor):
    register(visitor, "ben@example.com")
    wrong = login(visitor, "ben@example.com", "wrong password")
    unknown = login(visitor, "nobody@example.com")

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_email_can_only_be_used_once(visitor):
    register(visitor, "cy@example.com")
    assert register(visitor, "CY@example.com", "another password").status_code == 409
    assert login(visitor, "cy@example.com").status_code == 200


@pytest.mark.parametrize("email, password", [
    ("not-an-email", PASSWORD), ("d@example.com", "short"), ("", PASSWORD),
])
def test_bad_registrations_are_rejected(visitor, email, password):
    assert register(visitor, email, password).status_code == 422


def test_repeated_wrong_passwords_lock_the_account_for_a_while(visitor, monkeypatch):
    register(visitor, "eve@example.com")
    monkeypatch.setattr(auth, "MAX_FAILURES", 2)

    codes = [login(visitor, "eve@example.com", "guess").status_code for _ in range(3)]
    assert codes == [401, 401, 429]
    assert login(visitor, "eve@example.com").status_code == 429

    monkeypatch.setattr(auth, "FAILURE_WINDOW_SECONDS", 0)
    assert login(visitor, "eve@example.com").status_code == 200


def test_sessions_expire(visitor):
    register(visitor, "flo@example.com")
    token_hash = auth._token_hash(visitor.cookies[auth.COOKIE_NAME])

    with SessionLocal() as session:
        session.get(UserSession, token_hash).expires_at = (
            datetime.now(timezone.utc) - timedelta(seconds=1)
        )
        session.commit()

    assert visitor.get("/auth/me").json() is None
    assert upload(visitor).status_code == 401


def test_password_and_cookie_are_not_stored(visitor):
    register(visitor, "gus@example.com")
    token = visitor.cookies[auth.COOKIE_NAME]

    with SessionLocal() as session:
        user = session.query(User).filter(User.email == "gus@example.com").one()
        stored = [row.token_hash for row in session.query(UserSession)]
        assert PASSWORD not in user.password_hash
        assert token not in stored


def test_other_websites_cannot_use_the_api(visitor):
    def allowed(origin):
        headers = visitor.get("/health", headers={"Origin": origin}).headers
        return headers.get("access-control-allow-origin")

    assert allowed("http://localhost:5173") == "http://localhost:5173"
    assert allowed("https://evil.example") is None
