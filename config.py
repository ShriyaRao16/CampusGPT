import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    # Secrets come from environment variables, never from source code.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
    GEMINI_FALLBACK_MODELS = [m.strip() for m in os.environ.get("GEMINI_FALLBACK_MODELS", "").split(",") if m.strip()]
    # as_posix() keeps the SQLite URI valid on Windows paths.
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + (BASE_DIR / "campusgpt.db").as_posix()
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = BASE_DIR / "app" / "static" / "uploads"
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # reject uploads over 5 MB

    # Cookie hardening (also reduces CSRF risk).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"