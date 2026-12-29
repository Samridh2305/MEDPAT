import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def _path(name: str, default: str) -> Path:
    """Read a folder setting; relative paths start at the project folder."""
    return BASE_DIR / (os.getenv(name) or default)


class Settings:
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL") or "gpt-4.1-mini"
    OPENAI_EXTRACTION_MODEL = os.getenv("OPENAI_EXTRACTION_MODEL") or OPENAI_MODEL
    DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'medpat.db'}"

    # Web pages allowed to use the API with a user's sign-in cookie
    CORS_ALLOW_ORIGINS: List[str] = [
        origin.strip() for origin in
        (os.getenv("CORS_ALLOW_ORIGINS") or "http://localhost:5173").split(",")
    ]
    # Must be true when served over https, so the cookie is never sent over http
    COOKIE_SECURE = (os.getenv("COOKIE_SECURE") or "").lower() == "true"

    RAW_DATA_DIR = _path("RAW_DATA_DIR", "ml/data/raw")
    PROCESSED_DATA_DIR = _path("PROCESSED_DATA_DIR", "ml/data/processed")
    MODEL_DIR = _path("MODEL_DIR", "ml/models")


settings = Settings()
