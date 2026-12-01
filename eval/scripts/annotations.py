"""Shared helpers for the evaluation set: loading, evidence-quote matching, validation, agreement.

Annotation item (one JSON object per line in eval/annotations/*.jsonl):

    qid        unique id, e.g. "paper-mexas-003"
    doc_id     id from eval/manifest.json
    question   the question text
    type       "answerable" | "unanswerable" | "near_miss"
    answer     short reference answer (str) for answerable items; null otherwise
    evidence   [{"page": int, "quote": str}] for answerable items (quote is verbatim from that page);
               [] otherwise
    status     "draft" | "accepted" | "rejected"      (accepted/rejected only after human review)
    source     where the draft came from, e.g. "llm-draft:gemini-3.5-flash-lite"
    notes      free text

`near_miss` = the question reuses the document's vocabulary but asks for something it does not state.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # eval/
PROJECT = ROOT.parent
ANNOT = ROOT / "annotations"
DOCS = ROOT / "documents"
MANIFEST = ROOT / "manifest.json"

TYPES = ("answerable", "unanswerable", "near_miss")
STATUSES = ("draft", "accepted", "rejected")
MAX_QUOTE = 400


def _backend():
    if str(PROJECT) not in sys.path:
        sys.path.insert(0, str(PROJECT))
    from backend import ingestion  # noqa: PLC0415

    return ingestion


def norm(text: str) -> str:
    """Normalise for matching: unify quotes/dashes/ligatures, drop soft hyphens and line-break hyphens."""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("­", "").replace("’", "'").replace("‘", "'")
    text = text.replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    text = re.sub(r"-\s*\n\s*", "", text)  # "retrie-\nval" -> "retrieval"
    return re.sub(r"\s+", " ", text).strip().lower()


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def doc_ids() -> list[str]:
    return [d["id"] for d in load_manifest()["documents"]]


def load_pages(doc_id: str) -> list[tuple[int, str]]:
    """[(page_number, raw_text)] extracted with Citewell's own PDF parser (what the system sees)."""
    entry = next(d for d in load_manifest()["documents"] if d["id"] == doc_id)
    pages = _backend().extract_pages(str(DOCS / entry["file"]))
    return [(p.number or 1, p.text) for p in pages]


def pages_with_quote(pages: list[tuple[int, str]], quote: str) -> list[int]:
    """All page numbers whose text contains the quote (after normalisation)."""
    q = norm(quote)
    if len(q) < 15:
        return []
    return [number for number, text in pages if q in norm(text)]


def find_quote(pages: list[tuple[int, str]], quote: str, prefer: int | None = None) -> int | None:
    """A page containing the quote: `prefer` if it matches, else the first match, else None."""
    found = pages_with_quote(pages, quote)
    if not found:
        return None
    return prefer if prefer in found else found[0]


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, items: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")


def validate_item(item: dict, pages_by_doc: dict[str, list[tuple[int, str]]]) -> list[str]:
    errors: list[str] = []
    for key in ("qid", "doc_id", "question", "type", "status"):
        if not isinstance(item.get(key), str) or not item[key].strip():
            errors.append(f"missing/empty {key}")
    if errors:
        return errors
    if item["type"] not in TYPES:
        errors.append(f"bad type {item['type']!r}")
    if item["status"] not in STATUSES:
        errors.append(f"bad status {item['status']!r}")
    if item["doc_id"] not in pages_by_doc:
        errors.append(f"unknown doc_id {item['doc_id']!r}")
        return errors

    evidence = item.get("evidence") or []
    if item["type"] == "answerable":
        if not isinstance(item.get("answer"), str) or not item["answer"].strip():
            errors.append("answerable item needs a non-empty answer")
        if not evidence:
            errors.append("answerable item needs evidence")
        for ev in evidence:
            quote = ev.get("quote", "")
            if len(quote) > MAX_QUOTE:
                errors.append(f"quote longer than {MAX_QUOTE} chars")
            found = pages_with_quote(pages_by_doc[item["doc_id"]], quote)
            if not found:
                errors.append(f"quote not found verbatim in document: {quote[:60]!r}")
            elif ev.get("page") not in found:
                errors.append(f"evidence page {ev.get('page')} but quote is on page(s) {found}")
    else:
        if item.get("answer") is not None:
            errors.append(f"{item['type']} item must have answer null")
        if evidence:
            errors.append(f"{item['type']} item must have no evidence")
    return errors


def summarize(items: list[dict]) -> str:
    by_status = Counter(i["status"] for i in items)
    by_type = Counter(i["type"] for i in items)
    by_doc = Counter(i["doc_id"] for i in items)
    lines = [f"{len(items)} items", f"  status: {dict(by_status)}", f"  type:   {dict(by_type)}"]
    lines += [f"  {d}: {n}" for d, n in sorted(by_doc.items())]
    return "\n".join(lines)


def cohens_kappa(a: list[str], b: list[str]) -> float | None:
    """Cohen's kappa for two label sequences of equal length. None if undefined (no variation)."""
    if len(a) != len(b) or not a:
        raise ValueError("label lists must be non-empty and the same length")
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum((ca[k] / n) * (cb[k] / n) for k in set(a) | set(b))
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)
