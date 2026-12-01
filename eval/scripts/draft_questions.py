"""LLM-assisted DRAFT generation of evaluation questions. Every item is written with status "draft";
nothing here is ground truth until a human accepts it with review.py.

    python eval/scripts/draft_questions.py [--per-doc 8] [--docs paper-mexas ...]

Method (documented because it shapes what the dataset can claim):
  * answerable: the model sees ONE page excerpt and writes a self-contained question, a short answer and
    a verbatim supporting quote. The quote is then checked programmatically against the page text; items
    whose quote is not found are discarded. The page number comes from that check, not from the model.
  * unanswerable / near_miss: the model sees the document title and a few excerpts and writes questions
    the document does not answer. These CANNOT be verified by program; the human reviewer must confirm.
Threat to validity: drafts come from the same model family that is later evaluated. Human review,
rejection of weak items and the verbatim-evidence constraint mitigate this but do not remove it.
"""

import argparse
import json
import logging
import re
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import annotations as A

sys.path.insert(0, str(A.PROJECT))
from backend.config import Settings  # noqa: E402
from backend.embedding import DefaultEmbedder  # noqa: E402
from backend.llm import GeminiLLM  # noqa: E402
from backend.retrieval import ChunkRecord, VectorStore  # noqa: E402

logging.getLogger("citewell.llm").setLevel(logging.ERROR)


class ThrottledLLM:
    """Keeps under the free-tier limit (15 requests/minute) by spacing calls."""

    def __init__(self, llm, min_interval: float = 4.4):
        self.llm, self.min_interval, self._last, self._lock = llm, min_interval, 0.0, threading.Lock()

    def generate(self, prompt: str) -> str:
        with self._lock:
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
        return self.llm.generate(prompt)


CATEGORIES = [
    "a specific factual detail",
    "a number, date or quantity",
    "a list or set of items",
    "a reason, purpose or method (why/how)",
    "a definition or role of something named",
]
BAD_PHRASES = re.compile(
    r"\b(this passage|the passage|the text|this excerpt|the excerpt|above|the author states)\b", re.I
)

ANSWERABLE_PROMPT = """You are building an exam about a document. Below is an excerpt from page {page} of "{title}".

<excerpt>
{excerpt}
</excerpt>

Write ONE question about {category} that can be answered using ONLY this excerpt.
Rules:
- The question must be fully self-contained: a reader who has not seen the excerpt must understand it (name the subject; never say "the passage", "the text" or "above").
- It must have one short, unambiguous answer (at most 25 words).
- "quote" must be copied VERBATIM from the excerpt (one or two sentences, at most 300 characters) and contain the answer.
- Ask about substantive content (findings, definitions, obligations, requirements, numbers that matter). Do NOT ask about formatting instructions, prompt templates, worked examples, headers or file names.
- If the excerpt is boilerplate, references, a table of contents, a table of numbers, or otherwise unsuitable, reply {{"skip": true}}.

Reply with JSON only: {{"question": "...", "answer": "...", "quote": "..."}} or {{"skip": true}}"""

NEGATIVE_PROMPT = """You are building an exam about a document titled "{title}". Here are excerpts from it:

{excerpts}

Write exactly {n_un} UNANSWERABLE and {n_near} NEAR-MISS questions.
- UNANSWERABLE: a plausible, on-topic question that a reader of this document might ask but that the document does not answer anywhere (not a trick; just outside what it covers). Do NOT ask about things any document could answer, such as the date or the author.
- NEAR-MISS: a question that reuses specific terms or names from the excerpts but asks for a detail the excerpts do NOT state (for example a number, cause, comparison or name that is absent).
Each question must be self-contained and must not mention "the excerpt" or "the passage".

Reply with JSON only: {{"unanswerable": ["..."], "near_miss": ["..."]}}"""


def ask_json(llm, prompt: str) -> dict | None:
    try:
        raw = llm.generate(prompt)
    except Exception as exc:  # noqa: BLE001
        print("  LLM error:", str(exc)[:100], file=sys.stderr)
        return None
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def candidate_passages(pages: list[tuple[int, str]], want: int) -> list[tuple[int, str]]:
    """Evenly spaced page excerpts (~1500 chars), skipping thin and reference-like pages."""
    usable = []
    for number, text in pages:
        t = text.strip()
        if len(t) < 900:
            continue
        if re.search(r"^\s*(references|bibliography)\b", t[:200], re.I | re.M):
            continue
        if len(re.findall(r"\[\d+\]", t)) > 25 or len(re.findall(r"\b(19|20)\d{2}\b", t)) > 40:
            continue
        usable.append((number, t[:1600]))
    if len(usable) <= want:
        return usable
    step = len(usable) / want
    return [usable[int(i * step + step / 2)] for i in range(want)]


def draft_for_doc(llm, doc: dict, per_doc: int) -> list[dict]:
    pages = A.load_pages(doc["id"])
    passages = candidate_passages(pages, per_doc + 4)  # extras, because some are skipped or rejected
    jobs = [(i, n, text) for i, (n, text) in enumerate(passages)]

    def run(job):
        i, number, text = job
        res = ask_json(
            llm,
            ANSWERABLE_PROMPT.format(
                page=number, title=doc["title"], excerpt=text, category=CATEGORIES[i % len(CATEGORIES)]
            ),
        )
        if not res or res.get("skip"):
            return None
        q, a, quote = (res.get(k, "").strip() for k in ("question", "answer", "quote"))
        if not (q and a and quote) or BAD_PHRASES.search(q) or len(quote) > A.MAX_QUOTE or len(a) > 200:
            return None
        found = A.find_quote(pages, quote, prefer=number)
        if found is None:
            return None
        also = [p for p in A.pages_with_quote(pages, quote) if p != found]
        return {
            "doc_id": doc["id"],
            "question": q,
            "type": "answerable",
            "answer": a,
            "evidence": [{"page": found, "quote": quote}],
            "category": CATEGORIES[i % len(CATEGORIES)],
            "auto_notes": [f"quote also appears on page(s) {also[:6]}: ambiguous evidence"] if also else [],
        }

    with ThreadPoolExecutor(max_workers=3) as pool:
        got = [r for r in pool.map(run, jobs) if r]
    items = got[:per_doc]

    sample = [passages[k] for k in range(0, len(passages), max(1, len(passages) // 4))][:4]
    excerpts = "\n\n".join(f"[page {n}] {t[:700]}" for n, t in sample)
    neg = ask_json(llm, NEGATIVE_PROMPT.format(title=doc["title"], excerpts=excerpts, n_un=2, n_near=2))
    for kind in ("unanswerable", "near_miss"):
        for q in (neg or {}).get(kind, [])[:2]:
            if isinstance(q, str) and q.strip() and not BAD_PHRASES.search(q):
                items.append(
                    {
                        "doc_id": doc["id"],
                        "question": q.strip(),
                        "type": kind,
                        "answer": None,
                        "evidence": [],
                        "category": kind,
                    }
                )
    flag_possibly_answerable(llm, doc, pages, [i for i in items if i["type"] != "answerable"])
    return items


CHECK_PROMPT = """Passages from a document:

{passages}

Question: {question}

Do the passages above contain the answer to the question? Reply with one word: YES or NO."""


def flag_possibly_answerable(llm, doc, pages, negatives) -> None:
    """Retrieve with the real embedder and ask whether the top chunks answer each negative question.

    Flagged items are NOT removed: the flag tells the human reviewer to look at them first.
    """
    from backend.ingestion import Page, chunk_pages  # noqa: PLC0415

    settings = Settings(_env_file=None, chroma_dir=tempfile.mkdtemp(), collection_name="draftcheck")
    store = VectorStore(settings, DefaultEmbedder())
    records = chunk_pages([Page(n, t) for n, t in pages], 600, 100)
    store.add_document("d", doc["id"], [ChunkRecord(r.text, r.page, r.start, r.end) for r in records])
    for item in negatives:
        top = store.query("d", item["question"], 4)
        ctx = "\n\n".join(f"(page {c.page}) {c.text}" for c in top)
        try:
            verdict = llm.generate(CHECK_PROMPT.format(passages=ctx, question=item["question"]))
        except Exception:  # noqa: BLE001
            continue
        if verdict.strip().upper().startswith("YES"):
            item.setdefault("auto_notes", []).append(
                "auto-flag: top retrieved passages may answer this; check the document before accepting"
            )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-doc", type=int, default=8)
    ap.add_argument("--docs", nargs="*")
    ap.add_argument("--out", default="draft.jsonl")
    args = ap.parse_args()

    s = Settings()
    llm = ThrottledLLM(GeminiLLM(s.gemini_api_key, s.gemini_model, retries=5, retry_base_seconds=2))
    manifest = A.load_manifest()
    docs = [d for d in manifest["documents"] if not args.docs or d["id"] in args.docs]

    out = A.ANNOT / args.out
    existing = A.read_jsonl(out)
    done_docs = {i["doc_id"] for i in existing}  # re-running skips documents that already have drafts
    items = list(existing)
    for doc in docs:
        if doc["id"] in done_docs:
            print(f"skip {doc['id']} (already drafted)")
            continue
        print(f"drafting {doc['id']} ...", flush=True)
        new = draft_for_doc(llm, doc, args.per_doc)
        n = sum(1 for k in new if k["type"] == "answerable")
        print(f"  {n} answerable, {len(new) - n} negative")
        for k, item in enumerate(new, start=1):
            item.setdefault("auto_notes", [])
            item.update(
                qid=f"{doc['id']}-{k:03d}", status="draft", notes="", source=f"llm-draft:{s.gemini_model}"
            )
        items.extend(new)
        A.write_jsonl(out, items)  # save after each document so a crash loses little
    print(A.summarize(items))
    return 0


if __name__ == "__main__":
    sys.exit(main())
