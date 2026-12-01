"""Sources, citations, the abstention gate and claim verification."""

import pytest

from backend.prompts import ABSTAIN_MESSAGE
from backend.retrieval import RetrievedChunk
from backend.verification import (
    LLMVerifier,
    parse_citations,
    split_claims,
    verify_answer,
)

from .conftest import FakeLLM, upload

DOC = b"The Eiffel Tower is 330 metres tall. " * 20 + b"Mount Everest is the tallest mountain. " * 20


@pytest.fixture
def doc(client):
    return upload(client, "a.txt", DOC).json()["doc_id"]


def ask(client, doc_id, question="how tall is the Eiffel Tower", **extra):
    return client.post("/ask", data={"question": question, "doc_id": doc_id, **extra}).json()


def test_answer_includes_ranked_sources_with_provenance(client, doc, llm):
    llm.reply = "It is 330 metres tall [1]."
    body = ask(client, doc, k="3")
    assert body["answerable"] is True and body["abstained_by"] is None
    assert body["cited"] == [1]
    assert 1 <= len(body["sources"]) <= 3
    scores = [s["score"] for s in body["sources"]]
    assert scores == sorted(scores, reverse=True)
    first = body["sources"][0]
    assert first["id"] == 1 and first["page"] is None and first["end"] > first["start"]
    assert "Eiffel" in first["text"]


def test_prompt_numbers_sources_the_same_way_the_response_does(client, doc, llm):
    body = ask(client, doc)
    prompt = llm.prompts[-1]
    for s in body["sources"]:
        assert f"[{s['id']}] {s['text']}" in prompt


def test_model_abstention_is_reported(client, doc, llm):
    llm.reply = ABSTAIN_MESSAGE
    body = ask(client, doc)
    assert body["answerable"] is False and body["abstained_by"] == "model" and body["cited"] == []


def test_retrieval_gate_skips_the_llm(settings, make_client, llm):
    settings.min_relevance = 0.99
    c = make_client(settings)
    d = upload(c, "a.txt", DOC).json()["doc_id"]
    body = ask(c, d, "completely unrelated zebra quantum words")
    assert body["answerable"] is False and body["abstained_by"] == "retrieval_gate"
    assert body["answer"] == ABSTAIN_MESSAGE and body["sources"] == []
    assert llm.prompts == []  # no model call was made
    assert body["top_score"] < 0.99


def test_gate_off_when_zero_and_open_to_relevant_questions(settings, make_client, llm):
    settings.min_relevance = 0.3
    c = make_client(settings)
    d = upload(c, "a.txt", DOC).json()["doc_id"]
    body = ask(c, d, "Eiffel Tower 330 metres tall")
    assert body["answerable"] is True and body["top_score"] >= 0.3 and llm.prompts


def test_verification_off_by_default(client, doc):
    assert ask(client, doc)["verification"] is None


def test_verification_labels_each_claim(settings, make_client, llm):
    def reply(prompt):
        if "Verdict:" in prompt:
            return "SUPPORTED" if "330" in prompt.split("<claim>")[1] else "UNSUPPORTED"
        return "It is 330 metres tall [1]. It was built by aliens [1]. It is in Paris."

    llm.reply_fn = reply
    c = make_client(settings)
    d = upload(c, "a.txt", DOC).json()["doc_id"]
    body = ask(c, d, verify="true")
    status = {v["text"]: v["status"] for v in body["verification"]}
    assert status == {
        "It is 330 metres tall.": "supported",
        "It was built by aliens.": "unsupported",
        "It is in Paris.": "uncited",
    }


def test_no_verification_for_abstentions(settings, make_client, llm):
    llm.reply = ABSTAIN_MESSAGE
    c = make_client(settings)
    d = upload(c, "a.txt", DOC).json()["doc_id"]
    assert ask(c, d, verify="true")["verification"] is None


def test_parse_citations_ignores_invalid_and_dedupes():
    assert parse_citations("a [2] b [1][2] c [9] d [0]", 3) == [2, 1]
    assert parse_citations("no markers", 3) == []


def test_split_claims_handles_sentences_and_lines():
    assert split_claims("One. Two! Three?\nFour") == ["One.", "Two!", "Three?", "Four"]


def test_verify_answer_respects_claim_cap_and_passes_only_cited_evidence():
    seen = []

    class V:
        def supports(self, claim, evidence):
            seen.append(evidence)
            return True

    sources = [RetrievedChunk("alpha", 0, 0.9), RetrievedChunk("beta", 1, 0.8)]
    out = verify_answer("A [2]. B [1]. C [1]. D [2].", sources, V(), max_claims=2)
    assert [c.text for c in out] == ["A.", "B."] and seen == [["beta"], ["alpha"]]


def test_llm_verifier_parses_verdicts():
    for reply, expected in [
        ("SUPPORTED", True),
        (" supported.", True),
        ("UNSUPPORTED", False),
        ("maybe", False),
    ]:
        assert LLMVerifier(FakeLLM(reply)).supports("c", ["e"]) is expected
