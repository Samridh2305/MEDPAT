import os
import tempfile
from pathlib import Path

import pytest

# Must be set before anything imports common.config, so that tests never touch
# your real database or OpenAI account.
_folder = tempfile.mkdtemp(prefix="medpat-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_folder) / 'test.db'}"
os.environ["OPENAI_API_KEY"] = ""


@pytest.fixture(scope="session")
def main():
    """The real app, with its database tables created."""
    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parent.parent
    command.upgrade(Config(root / "alembic.ini"), "head")
    import main
    return main
