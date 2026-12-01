"""M1 regression tests. The LLM is faked so no API key or network is needed."""
import os

os.environ.setdefault("GEMINI_API_KEY", "test-key")

import pytest
from fastapi.testclient import TestClient

from backend import main


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    monkeypatch.setattr(main, "generate", lambda prompt: "FAKE:" + prompt[-40:].strip())


@pytest.fixture
def client():
    return TestClient(main.app)


def upload(client, name, content, ctype="text/plain"):
    return client.post("/upload", files={"file": (name, content, ctype)})


def test_upload_returns_doc_id_and_integer_count(client):
    r = upload(client, "a.txt", b"Paris is the capital of France. " * 50)
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body["chunks_created"], int) and body["chunks_created"] > 0
    assert len(body["doc_id"]) == 32


def test_two_uploads_do_not_collide_and_are_isolated(client):
    a = upload(client, "a.txt", b"The zebra lives in the savanna. " * 30).json()
    b = upload(client, "b.txt", b"Quantum chromodynamics describes quarks. " * 30).json()
    assert a["doc_id"] != b["doc_id"]
    got_a = main.collection.get(where={"doc_id": a["doc_id"]})
    got_b = main.collection.get(where={"doc_id": b["doc_id"]})
    assert len(got_a["ids"]) == a["chunks_created"]
    assert len(got_b["ids"]) == b["chunks_created"]
    res = main.collection.query(
        query_texts=["zebra savanna"], n_results=3, where={"doc_id": b["doc_id"]}
    )
    assert all("zebra" not in d for d in res["documents"][0])


def test_ask_unknown_doc_is_404(client):
    r = client.post("/ask", data={"question": "hi", "doc_id": "nope"})
    assert r.status_code == 404


def test_ask_and_summarize_work_with_doc_id(client):
    d = upload(client, "a.txt", b"Water boils at 100 degrees Celsius. " * 20).json()
    assert client.post("/ask", data={"question": "boiling point?", "doc_id": d["doc_id"]}).status_code == 200
    assert client.post("/summarize", data={"doc_id": d["doc_id"]}).status_code == 200


def test_path_traversal_filename_writes_nothing_outside_temp(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    r = upload(client, "../../evil.txt", b"hello world " * 10)
    assert r.status_code == 200
    assert r.json()["filename"] == "evil.txt"
    assert list(tmp_path.iterdir()) == []


def test_wrong_type_rejected(client):
    assert upload(client, "x.exe", b"MZ").status_code == 415


def test_oversize_rejected(client, monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 100)
    assert upload(client, "big.txt", b"a" * 500).status_code == 413


def test_empty_file_and_whitespace_only_rejected(client):
    assert upload(client, "e.txt", b"").status_code == 422
    assert upload(client, "w.txt", b"   \n  ").status_code == 422


def test_corrupt_pdf_is_422_not_500(client):
    assert upload(client, "bad.pdf", b"not a pdf", "application/pdf").status_code == 422


def test_cors_allows_dev_origin(client):
    r = client.options(
        "/ask",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_k_is_bounded(client):
    r = client.post("/ask", data={"question": "q", "doc_id": "x", "k": 999})
    assert r.status_code == 422


# --- LLM retry behaviour (uses the real `generate`, with a fake Gemini client) ---
class _FakeModels:
    def __init__(self, failures, code=503):
        self.calls, self.failures, self.code = 0, failures, code

    def generate_content(self, model, contents):
        from google.genai import errors

        self.calls += 1
        if self.calls <= self.failures:
            raise errors.ServerError(self.code, {"error": {"message": "busy"}})

        class R:
            text = "ok"

        return R()


def _real_generate(monkeypatch, models):
    monkeypatch.setattr(main, "LLM_RETRY_BASE_SECONDS", 0)
    monkeypatch.setattr(main, "get_llm_client", lambda: type("C", (), {"models": models})())
    return main.generate


def test_generate_retries_transient_errors(monkeypatch):
    models = _FakeModels(failures=2)
    monkeypatch.undo()  # drop the autouse fake so the real generate runs
    real = _real_generate(monkeypatch, models)
    assert real("hi") == "ok"
    assert models.calls == 3


def test_generate_gives_503_after_retries_exhausted(monkeypatch):
    from fastapi import HTTPException

    models = _FakeModels(failures=99)
    monkeypatch.undo()
    real = _real_generate(monkeypatch, models)
    with pytest.raises(HTTPException) as e:
        real("hi")
    assert e.value.status_code == 503
    assert models.calls == main.LLM_RETRIES + 1
