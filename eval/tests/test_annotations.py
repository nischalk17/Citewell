"""Tests for the evaluation-set tooling (no network, no real documents needed)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import annotations as A  # noqa: E402

PAGES = {
    "d": [
        (1, "Retrieval-augmented genera-\ntion improves factuality.\nThe cache holds 4096 entries."),
        (2, "Results were “strong” in all tasks – see Table 3.\nThe cache holds 4096 entries."),
    ]
}


def item(**over):
    base = {
        "qid": "d-001",
        "doc_id": "d",
        "question": "How many entries does the cache hold?",
        "type": "answerable",
        "answer": "4096",
        "evidence": [{"page": 1, "quote": "The cache holds 4096 entries."}],
        "status": "draft",
    }
    base.update(over)
    return base


def test_norm_handles_hyphenation_quotes_and_whitespace():
    assert A.norm("genera-\ntion  “X” – y") == 'generation "x" - y'


def test_quote_matching_survives_pdf_hyphenation():
    assert A.pages_with_quote(PAGES["d"], "Retrieval-augmented generation improves factuality.") == [1]


def test_repeated_quote_prefers_the_page_the_model_saw():
    q = "The cache holds 4096 entries."
    assert A.pages_with_quote(PAGES["d"], q) == [1, 2]
    assert A.find_quote(PAGES["d"], q, prefer=2) == 2
    assert A.find_quote(PAGES["d"], q) == 1
    assert A.find_quote(PAGES["d"], "not in the document at all") is None
    assert A.find_quote(PAGES["d"], "short") is None  # too short to be meaningful evidence


def test_valid_answerable_item_passes():
    assert A.validate_item(item(), PAGES) == []
    assert (
        A.validate_item(item(evidence=[{"page": 2, "quote": "The cache holds 4096 entries."}]), PAGES) == []
    )


@pytest.mark.parametrize(
    "over, fragment",
    [
        (
            {"evidence": [{"page": 1, "quote": "A sentence that is nowhere in the document."}]},
            "not found verbatim",
        ),
        ({"evidence": [{"page": 2, "quote": "Retrieval-augmented generation improves factuality."}]}, "page"),
        ({"evidence": []}, "needs evidence"),
        ({"answer": ""}, "non-empty answer"),
        ({"type": "weird"}, "bad type"),
        ({"status": "maybe"}, "bad status"),
        ({"doc_id": "nope"}, "unknown doc_id"),
        ({"question": ""}, "missing/empty question"),
        ({"evidence": [{"page": 1, "quote": "x" * 500}]}, "longer than"),
    ],
)
def test_invalid_items_are_reported(over, fragment):
    errors = A.validate_item(item(**over), PAGES)
    assert errors and any(fragment in e for e in errors), errors


@pytest.mark.parametrize("kind", ["unanswerable", "near_miss"])
def test_negative_items_must_have_no_answer_or_evidence(kind):
    ok = item(type=kind, answer=None, evidence=[])
    assert A.validate_item(ok, PAGES) == []
    assert A.validate_item({**ok, "answer": "x"}, PAGES)
    assert A.validate_item({**ok, "evidence": [{"page": 1, "quote": "The cache holds 4096 entries."}]}, PAGES)


def test_cohens_kappa_known_values():
    assert A.cohens_kappa(["a", "r", "a", "r"], ["a", "r", "a", "r"]) == pytest.approx(1.0)
    assert A.cohens_kappa(["a", "a", "r", "r"], ["r", "r", "a", "a"]) == pytest.approx(-1.0)
    # observed 0.7; chance = 0.7*0.6 + 0.3*0.4 = 0.54; kappa = (0.7 - 0.54) / 0.46
    a = ["y"] * 5 + ["y"] * 2 + ["n"] * 1 + ["n"] * 2
    b = ["y"] * 5 + ["n"] * 2 + ["y"] * 1 + ["n"] * 2
    assert A.cohens_kappa(a, b) == pytest.approx(0.16 / 0.46)
    assert A.cohens_kappa(["a", "a"], ["a", "a"]) is None  # undefined without variation
    with pytest.raises(ValueError):
        A.cohens_kappa([], [])


def test_jsonl_roundtrip_and_summary(tmp_path):
    items = [item(), item(qid="d-002", type="unanswerable", answer=None, evidence=[], status="accepted")]
    path = tmp_path / "x.jsonl"
    A.write_jsonl(path, items)
    assert A.read_jsonl(path) == items
    assert A.read_jsonl(tmp_path / "missing.jsonl") == []
    assert "2 items" in A.summarize(items) and "accepted" in A.summarize(items)
