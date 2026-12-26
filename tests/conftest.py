import os
import tempfile
from pathlib import Path

# Must be set before anything imports common.config, so that tests never touch
# your real database or OpenAI account.
_folder = tempfile.mkdtemp(prefix="medpat-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_folder) / 'test.db'}"
os.environ["OPENAI_API_KEY"] = ""
