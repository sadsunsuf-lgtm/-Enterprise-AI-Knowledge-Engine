"""All settings come from environment variables or the .env file in the main folder."""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, make_url

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_SIZE = 384
MAX_FILE_MB = 20
GROQ_MODEL = os.environ.get("GROQ_MODEL") or "openai/gpt-oss-120b"


def app_password() -> str:
    password = os.environ.get("APP_PASSWORD", "")
    if len(password) < 8:
        raise RuntimeError("Set APP_PASSWORD in the .env file, with at least 8 characters.")
    return password


def database_url() -> URL:
    """Uses DATABASE_URL if it is set, and otherwise builds the address from the DB_ settings."""
    full = os.environ.get("DATABASE_URL")
    if full:
        return make_url(full.replace("postgres://", "postgresql://", 1)).set(drivername="postgresql+psycopg")
    return URL.create(
        "postgresql+psycopg",
        username=os.environ.get("DB_USER") or "knowledge",
        password=os.environ.get("DB_PASSWORD") or None,
        host=os.environ.get("DB_HOST") or "localhost",
        port=int(os.environ.get("DB_PORT") or 5432),
        database=os.environ.get("DB_NAME") or "knowledge_base",
    )
