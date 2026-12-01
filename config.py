"""Application configuration kept independent from the UI."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
DATABASE_PATH = DATA_DIR / "bookmarks.db"

load_dotenv(ROOT_DIR / ".env")

X_API_BASE_URL = "https://api.x.com/2"
X_CLIENT_ID = os.getenv("X_CLIENT_ID", "").strip()
X_CLIENT_SECRET = os.getenv("X_CLIENT_SECRET", "").strip()
X_USER_ACCESS_TOKEN = os.getenv("X_USER_ACCESS_TOKEN", "").strip()
X_REFRESH_TOKEN = os.getenv("X_REFRESH_TOKEN", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
EMBEDDING_MODEL = "text-embedding-3-small"
TRANSLATION_MODEL = "gpt-5-mini"


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
