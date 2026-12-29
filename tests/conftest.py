import os
import tempfile
import uuid
from pathlib import Path

import pytest

# Must be set before anything imports common.config, so that tests never touch
# your real database or OpenAI account.
_folder = tempfile.mkdtemp(prefix="medpat-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_folder) / 'test.db'}"
os.environ["OPENAI_API_KEY"] = ""
os.environ["COOKIE_SECURE"] = ""  # the test client uses http


@pytest.fixture(scope="session")
def main():
    """The real app, with its database tables created."""
    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parent.parent
    command.upgrade(Config(root / "alembic.ini"), "head")
    import main
    return main


@pytest.fixture
def new_client(main):
    """Make separate browsers, each signed in to its own new account."""
    from fastapi.testclient import TestClient

    def make():
        client = TestClient(main.app)
        response = client.post("/auth/register", json={
            "email": f"{uuid.uuid4()}@example.com", "password": "test-password",
        })
        assert response.status_code == 201
        return client

    return make


@pytest.fixture
def client(new_client):
    return new_client()
