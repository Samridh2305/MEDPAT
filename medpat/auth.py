"""Accounts, sign-in sessions, and the `current_user` check for endpoints."""
import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Cookie, Response
from sqlalchemy.exc import IntegrityError

from common.config import settings
from db.engine import SessionLocal
from db.tables import User, UserSession
from exceptions.custom_exceptions import (
    EmailTakenException,
    NotSignedInException,
    TooManySignInsException,
    WrongPasswordException,
)
from medpat.schema import RegisterRequest, SignInRequest, UserResponse

COOKIE_NAME = "medpat_session"
SESSION_LIFETIME = timedelta(days=7)

# After this many wrong passwords for one email, it is locked for a while.
# Counted in memory, so each server process keeps its own count.
MAX_FAILURES = 10
FAILURE_WINDOW_SECONDS = 15 * 60


@dataclass(frozen=True)
class CurrentUser:
    user_id: UUID
    email: str


def _scrypt(password: str, salt: bytes) -> bytes:
    # OWASP's recommended cost for scrypt with 16 MB of memory
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt, expected = (bytes.fromhex(part) for part in stored.split("$"))
    return hmac.compare_digest(_scrypt(password, salt), expected)


# Checked when an email is unknown, so that takes as long as a wrong password
# and does not reveal which emails have accounts.
_UNUSED_HASH = hash_password(secrets.token_hex())


class FailedSignIns:
    def __init__(self):
        self._times: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def check(self, email: str) -> None:
        with self._lock:
            self._forget_old()
            if len(self._times.get(email, [])) >= MAX_FAILURES:
                raise TooManySignInsException()

    def add(self, email: str) -> None:
        with self._lock:
            self._times.setdefault(email, []).append(time.monotonic())

    def clear(self, email: str) -> None:
        with self._lock:
            self._times.pop(email, None)

    def _forget_old(self) -> None:
        oldest = time.monotonic() - FAILURE_WINDOW_SECONDS
        recent = {
            email: [moment for moment in times if moment > oldest]
            for email, times in self._times.items()
        }
        self._times = {email: times for email, times in recent.items() if times}


failed_sign_ins = FailedSignIns()


def _token_hash(token: str) -> str:
    # The token is long and random, so a fast hash is enough
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(response: Response, user_id: UUID) -> None:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)

    with SessionLocal() as session:
        session.query(UserSession).filter(UserSession.expires_at <= now).delete()
        session.add(UserSession(
            token_hash=_token_hash(token),
            user_id=user_id,
            expires_at=now + SESSION_LIFETIME,
        ))
        session.commit()

    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
    )


def find_user(token: str | None) -> CurrentUser | None:
    if not token:
        return None

    with SessionLocal() as session:
        user = (
            session.query(User)
            .join(UserSession, UserSession.user_id == User.user_id)
            .filter(
                UserSession.token_hash == _token_hash(token),
                UserSession.expires_at > datetime.now(timezone.utc),
            )
            .one_or_none()
        )
        return CurrentUser(user.user_id, user.email) if user else None


def current_user(
        token: str | None = Cookie(None, alias=COOKIE_NAME),
) -> CurrentUser:
    """Endpoint dependency: the signed-in user, or a 401 response."""
    user = find_user(token)
    if user is None:
        raise NotSignedInException()
    return user


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(payload: RegisterRequest, response: Response):
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    try:
        with SessionLocal() as session:
            session.add(user)
            session.commit()
            user_id = user.user_id
    except IntegrityError as exc:
        raise EmailTakenException() from exc

    start_session(response, user_id)
    return UserResponse(email=payload.email)


@router.post("/login", response_model=UserResponse)
def login(payload: SignInRequest, response: Response):
    failed_sign_ins.check(payload.email)

    with SessionLocal() as session:
        user = session.query(User).filter(User.email == payload.email).one_or_none()

    stored = user.password_hash if user else _UNUSED_HASH
    if not password_matches(payload.password, stored) or user is None:
        failed_sign_ins.add(payload.email)
        raise WrongPasswordException()

    failed_sign_ins.clear(payload.email)
    start_session(response, user.user_id)
    return UserResponse(email=user.email)


@router.post("/logout", status_code=204)
def logout(
        response: Response,
        token: str | None = Cookie(None, alias=COOKIE_NAME),
) -> None:
    if token:
        with SessionLocal() as session:
            session.query(UserSession).filter(
                UserSession.token_hash == _token_hash(token)
            ).delete()
            session.commit()

    response.delete_cookie(COOKIE_NAME)


@router.get("/me", response_model=UserResponse | None)
def me(token: str | None = Cookie(None, alias=COOKIE_NAME)):
    """The signed-in user, or null."""
    user = find_user(token)
    return UserResponse(email=user.email) if user else None
