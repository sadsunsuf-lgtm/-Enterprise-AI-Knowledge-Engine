from types import SimpleNamespace

import groq
import httpx
import pytest

import ai_utils
import main


def upload(api, name="rules.txt", text="Employees get 25 holidays."):
    return api.post("/documents", files={"file": (name, text.encode())})


@pytest.fixture
def ai(monkeypatch):
    """A stand-in for Groq that keeps the messages it gets."""
    fake = SimpleNamespace(messages=None, answer="They get 25 days [1].", error=None)

    def create(**options):
        fake.messages = options["messages"]
        if fake.error:
            raise fake.error
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=fake.answer))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(ai_utils, "groq_client", lambda: client)
    return fake


@pytest.mark.parametrize("method, path", [
    ("GET", "/documents"), ("POST", "/documents"), ("DELETE", "/documents"), ("DELETE", "/documents/1"), ("POST", "/ask"),
])
def test_everything_needs_the_password(api, method, path):
    upload(api)
    for headers in ({"Authorization": ""}, {"Authorization": "Bearer wrong"}, {"Authorization": "Bearer é".encode("latin-1")}):
        assert api.request(method, path, headers=headers).status_code == 401
    assert len(api.get("/documents").json()) == 1


def test_only_the_health_check_is_open(api):
    assert api.get("/health", headers={"Authorization": ""}).json() == {"status": "ok"}


def test_does_not_start_without_a_password(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "short")
    with pytest.raises(RuntimeError, match="APP_PASSWORD"):
        main.app_password()


def test_the_same_file_is_saved_once(api):
    assert upload(api).status_code == 201
    again = upload(api, name="copy.txt")
    assert again.status_code == 409 and "rules.txt" in again.json()["detail"]
    assert len(api.get("/documents").json()) == 1


def test_a_new_version_replaces_the_old_one(api, ai):
    upload(api)
    assert upload(api, text="Employees get 30 holidays.").json()["replaced"] is True
    sources = api.post("/ask", json={"question": "How many holidays?"}).json()["sources"]
    assert [source["text"] for source in sources] == ["Employees get 30 holidays."]


def test_a_bad_new_version_keeps_the_old_one(api):
    upload(api)
    assert upload(api, text=" ").status_code == 400
    assert len(api.get("/documents").json()) == 1


def test_one_document_or_all_can_be_deleted(api):
    for number in range(3):
        upload(api, name=f"{number}.txt", text=f"Text {number}")
    first = api.get("/documents").json()[0]
    assert api.delete(f"/documents/{first['id']}").status_code == 200
    assert api.delete(f"/documents/{first['id']}").status_code == 404
    assert [d["name"] for d in api.get("/documents").json()] == ["1.txt", "2.txt"]
    assert api.delete("/documents").json() == {"deleted": 2}


def test_large_files_are_refused(api, monkeypatch):
    monkeypatch.setattr(main, "MAX_FILE_MB", 0)
    assert upload(api).status_code == 413


def test_answer_comes_with_the_text_that_was_used(api, ai):
    upload(api)
    upload(api, name="food.txt", text="Lunch is soup.")
    result = api.post("/ask", json={"question": "How many holidays do employees get?"}).json()
    assert result["answer"] == "They get 25 days [1]."
    assert result["sources"][0] == {
        "number": 1, "name": "rules.txt", "page": None, "text": "Employees get 25 holidays.", "cited": True,
    }
    assert result["sources"][1]["cited"] is False
    assert "Employees get 25 holidays." in ai.messages[0]["content"]


def test_no_documents_means_no_ai_call(api, ai):
    assert "no documents" in api.post("/ask", json={"question": "Hello?"}).json()["answer"]
    assert ai.messages is None


def groq_error(kind, status, message):
    response = httpx.Response(status, request=httpx.Request("POST", "https://groq.test"))
    return kind(message, response=response, body=None)


@pytest.mark.parametrize("error, message", [
    (groq_error(groq.AuthenticationError, 401, "secret detail"), "GROQ_API_KEY"),
    (groq_error(groq.RateLimitError, 429, "secret detail"), "wait a minute"),
    (groq_error(groq.BadRequestError, 400, "model_decommissioned"), "GROQ_MODEL"),
    (groq.APIConnectionError(request=httpx.Request("POST", "https://groq.test")), "did not answer"),
])
def test_ai_errors_are_explained_without_details(api, ai, error, message):
    upload(api)
    ai.error = error
    response = api.post("/ask", json={"question": "Hello?"})
    assert response.status_code == 502
    assert message in response.json()["detail"] and "secret detail" not in response.text


def test_citation_styles():
    assert ai_utils.clean_citations("A【1†L1】 b [2, 3] c [4]") == "A[1] b [2][3] c [4]"
