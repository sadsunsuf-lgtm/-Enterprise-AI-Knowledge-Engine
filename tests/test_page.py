"""Runs the page against the real API, without a browser."""
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from streamlit.testing.v1 import AppTest

import ai_utils

APP = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")


@pytest.fixture
def page(api, monkeypatch):
    def send(method, url, timeout=None, **options):
        response = api.request(method, url.replace("http://localhost:8000", ""), **options)
        return SimpleNamespace(ok=response.is_success, status_code=response.status_code, json=response.json)

    monkeypatch.delenv("BACKEND_URL", raising=False)
    monkeypatch.setattr(requests, "request", send)
    message = SimpleNamespace(content="It costs $5 [1].")
    create = lambda **_: SimpleNamespace(choices=[SimpleNamespace(message=message)])  # noqa: E731
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(ai_utils, "groq_client", lambda: client)
    return AppTest.from_file(APP, default_timeout=30).run()


def log_in(page, password="test-password"):
    page.text_input[0].set_value(password)
    return page.button[0].click().run()


def button(page, label):
    return next(button for button in page.button if button.label == label)


def test_wrong_password_shows_nothing(page):
    log_in(page, "wrong")
    assert "not correct" in page.error[0].value
    assert not page.sidebar.button


def test_question_shows_and_keeps_the_answer(api, page):
    api.post("/documents", files={"file": ("price_*list*.txt", b"Soup costs 5 dollars.")})
    log_in(page)
    page.text_input[0].set_value("What does soup cost?")
    button(page, "Ask").click().run()
    for _ in range(2):
        assert not page.exception and not page.error
        assert any("\\$5" in text.value for text in page.markdown)
        assert "Soup costs 5 dollars." in [text.value for text in page.text]
        page.run()


def test_document_can_be_deleted(api, page):
    api.post("/documents", files={"file": ("a.txt", b"Text")})
    log_in(page)
    button(page, "✕").click().run()
    assert api.get("/documents").json() == []
    assert "was deleted" in page.success[0].value


def test_backend_that_is_down_is_explained(page, monkeypatch):
    def down(*_, **__):
        raise requests.ConnectionError

    monkeypatch.setattr(requests, "request", down)
    log_in(page)
    assert "can't be reached" in page.error[0].value
