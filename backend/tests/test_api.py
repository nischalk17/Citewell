"""HTTP-level behaviour with a fake LLM and fake embedder."""

import pytest

from .conftest import upload


def test_upload_returns_doc_id_and_integer_count(client):
    r = upload(client, "a.txt", b"Paris is the capital of France. " * 50)
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body["chunks_created"], int) and body["chunks_created"] > 0
    assert len(body["doc_id"]) == 32 and body["pages"] == 1


def test_ask_is_scoped_to_its_document(client, llm):
    a = upload(client, "a.txt", b"The zebra lives in the savanna. " * 30).json()
    b = upload(client, "b.txt", b"Quantum chromodynamics describes quarks. " * 30).json()
    assert a["doc_id"] != b["doc_id"]
    r = client.post("/ask", data={"question": "what describes quarks", "doc_id": b["doc_id"]})
    assert r.status_code == 200 and r.json()["answer"] == "FAKE-ANSWER"
    assert "zebra" not in llm.prompts[-1] and "quarks" in llm.prompts[-1]


def test_ask_unknown_doc_is_404(client):
    assert client.post("/ask", data={"question": "hi", "doc_id": "nope"}).status_code == 404


def test_summarize_translate_and_delete(client):
    d = upload(client, "a.txt", b"Water boils at 100 degrees Celsius. " * 20).json()
    s = client.post("/summarize", data={"doc_id": d["doc_id"]}).json()
    assert s["summary"] == "FAKE-ANSWER"
    assert client.post("/translate", data={"text": "hello"}).json() == {"nepali_translation": "FAKE-ANSWER"}
    assert client.delete(f"/documents/{d['doc_id']}").status_code == 200
    assert client.post("/ask", data={"question": "q", "doc_id": d["doc_id"]}).status_code == 404
    assert client.delete(f"/documents/{d['doc_id']}").status_code == 404
    assert client.post("/summarize", data={"doc_id": d["doc_id"]}).status_code == 404


def test_summarize_rejects_absurdly_long_documents(settings, make_client):
    settings.max_summary_chars = 50
    c = make_client(settings)
    d = upload(c, "a.txt", b"word " * 200).json()
    assert c.post("/summarize", data={"doc_id": d["doc_id"]}).status_code == 413


def test_path_traversal_filename_writes_nothing_outside_temp(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    before = set(tmp_path.iterdir())
    r = upload(client, "../../evil.txt", b"hello world " * 10)
    assert r.status_code == 200 and r.json()["filename"] == "evil.txt"
    assert set(tmp_path.iterdir()) == before


def test_wrong_type_rejected(client):
    assert upload(client, "x.exe", b"MZ").status_code == 415


def test_oversize_rejected(settings, make_client):
    settings.max_upload_mb = 0
    assert upload(make_client(settings), "big.txt", b"a" * 500).status_code == 413


def test_empty_and_whitespace_only_rejected(client):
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


@pytest.mark.parametrize(
    "data", [{"question": "q", "doc_id": "x", "k": 999}, {"question": "", "doc_id": "x"}]
)
def test_input_bounds(client, data):
    assert client.post("/ask", data=data).status_code == 422


def test_llm_errors_map_to_http_codes(settings, make_client, llm):
    from backend.llm import LLMError, LLMNotConfigured, LLMUnavailable

    c = make_client(settings)
    d = upload(c, "a.txt", b"some text here " * 10).json()
    for exc, code in [(LLMUnavailable, 503), (LLMError, 502), (LLMNotConfigured, 500)]:
        llm.generate = lambda p, exc=exc: (_ for _ in ()).throw(exc("x"))
        assert c.post("/ask", data={"question": "q", "doc_id": d["doc_id"]}).status_code == code
        assert (
            c.post("/ask", data={"question": "q", "doc_id": d["doc_id"], "verify": "true"}).status_code
            == code
        )
