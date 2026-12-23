"""The tests need a PostgreSQL server with pgvector, such as the one from "docker compose up -d db".
They use their own database (knowledge_test), so your documents are safe. The AI models are stand-ins."""
import hashlib
import os
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import settings  # noqa: E402

server = settings.database_url()
os.environ["DATABASE_URL"] = server.set(database="knowledge_test").render_as_string(hide_password=False)
os.environ["APP_PASSWORD"] = "test-password"


@pytest.fixture(scope="session")
def database():
    engine = create_engine(server, isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        connection.execute(text("DROP DATABASE IF EXISTS knowledge_test WITH (FORCE)"))
        connection.execute(text("CREATE DATABASE knowledge_test"))


def fake_embeddings(texts):
    """Texts that share words are close to each other."""
    vectors = []
    for item in texts:
        vector = [0.01] * settings.EMBEDDING_SIZE
        for word in item.lower().split():
            vector[int(hashlib.md5(word.strip(".,?").encode()).hexdigest(), 16) % settings.EMBEDDING_SIZE] += 1.0
        vectors.append(vector)
    return vectors


@pytest.fixture
def api(database, monkeypatch):
    from fastapi.testclient import TestClient

    import main

    monkeypatch.setattr(main, "get_embeddings", fake_embeddings)
    with TestClient(main.app, headers={"Authorization": "Bearer test-password"}) as client:
        client.delete("/documents")
        yield client
