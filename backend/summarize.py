"""Long-document summarisation (map-reduce) with an on-disk cache keyed by document."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import Settings
from .llm import LLM
from .prompts import build_combine_prompt, build_summary_prompt

_DOC_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def summarize_text(text: str, llm: LLM, settings: Settings) -> tuple[str, int]:
    """Return (summary, number_of_llm_calls). Short texts take one call."""
    if len(text) <= settings.summary_single_pass_chars:
        return llm.generate(build_summary_prompt(text)), 1

    splitter = RecursiveCharacterTextSplitter(chunk_size=settings.summary_section_chars, chunk_overlap=0)
    sections = splitter.split_text(text)
    calls = len(sections)
    with ThreadPoolExecutor(max_workers=max(1, settings.summary_workers)) as pool:
        partials = list(pool.map(lambda s: llm.generate(build_summary_prompt(s)), sections))

    # Reduce hierarchically until the partial summaries fit in one prompt.
    while len(partials) > 1:
        groups = _group(partials, settings.summary_single_pass_chars)
        merged: list[str] = []
        for group in groups:
            if len(group) == 1:
                merged.append(group[0])
            else:
                merged.append(llm.generate(build_combine_prompt(group)))
                calls += 1
        partials = merged
    return partials[0], calls


def _group(items: list[str], max_chars: int) -> list[list[str]]:
    """Greedy grouping under a size budget; always merges at least two items so it terminates."""
    groups: list[list[str]] = []
    current: list[str] = []
    size = 0
    for item in items:
        if current and size + len(item) > max_chars and len(current) >= 2:
            groups.append(current)
            current, size = [], 0
        current.append(item)
        size += len(item)
    if current:
        groups.append(current)
    return groups


class SummaryCache:
    def __init__(self, directory: str):
        self.dir = Path(directory)

    def _path(self, doc_id: str) -> Path | None:
        return self.dir / f"{doc_id}.json" if _DOC_ID_RE.match(doc_id) else None

    def get(self, doc_id: str, model: str) -> dict | None:
        path = self._path(doc_id)
        if path is None or not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if data.get("model") == model else None  # a different model -> regenerate

    def put(self, doc_id: str, model: str, summary: str, calls: int) -> None:
        path = self._path(doc_id)
        if path is None:
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"model": model, "summary": summary, "llm_calls": calls}), encoding="utf-8"
        )

    def delete(self, doc_id: str) -> None:
        path = self._path(doc_id)
        if path is not None and path.exists():
            path.unlink()
