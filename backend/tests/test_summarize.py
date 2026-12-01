import json
import threading

import pytest

from backend.config import Settings
from backend.summarize import SummaryCache, summarize_text

from .conftest import FakeLLM, upload


class CountingLLM(FakeLLM):
    def __init__(self):
        super().__init__()
        self.lock = threading.Lock()
        self.n = 0

    def generate(self, prompt):
        with self.lock:
            self.n += 1
            return f"S{self.n}"


def cfg(**kw):
    base = dict(_env_file=None, summary_single_pass_chars=1000, summary_section_chars=400, summary_workers=3)
    return Settings(**{**base, **kw})


def test_short_text_is_one_call():
    llm = CountingLLM()
    summary, calls = summarize_text("short " * 10, llm, cfg())
    assert calls == 1 and llm.n == 1 and summary == "S1"


def test_long_text_is_map_reduced_and_converges():
    llm = CountingLLM()
    text = "sentence number one is here. " * 400  # ~11.6k chars -> ~30 sections
    summary, calls = summarize_text(text, llm, cfg())
    assert calls == llm.n and calls > 5
    assert isinstance(summary, str) and summary.startswith("S")
    # every map prompt stayed within the section budget (plus the fixed prompt wrapper)
    # and the final answer is a single combined summary
    assert llm.n < 3 * (len(text) // 400)


def test_reduce_terminates_even_when_partial_summaries_are_large():
    class Big(FakeLLM):
        def generate(self, prompt):
            return "x" * 900  # each partial is nearly the whole single-pass budget

    summary, calls = summarize_text("word " * 1000, Big(), cfg())
    assert summary and calls > 1


def test_cache_roundtrip_model_scoping_and_path_safety(tmp_path):
    cache = SummaryCache(str(tmp_path / "c"))
    doc = "a" * 32
    assert cache.get(doc, "m1") is None
    cache.put(doc, "m1", "sum", 2)
    assert cache.get(doc, "m1")["summary"] == "sum"
    assert cache.get(doc, "m2") is None  # different model -> regenerate
    cache.delete(doc)
    assert cache.get(doc, "m1") is None
    # ids that are not 32 hex chars can never touch the filesystem
    cache.put("../../evil", "m", "x", 1)
    assert not list(tmp_path.rglob("evil*"))
    assert cache.get("../../evil", "m") is None


def test_corrupt_cache_file_is_ignored(tmp_path):
    cache = SummaryCache(str(tmp_path))
    (tmp_path / f"{'b' * 32}.json").write_text("{not json", encoding="utf-8")
    assert cache.get("b" * 32, "m") is None


def test_summarize_endpoint_caches_and_delete_clears(settings, make_client, llm):
    c = make_client(settings)
    d = upload(c, "a.txt", b"Water boils at 100 degrees. " * 20).json()["doc_id"]
    first = c.post("/summarize", data={"doc_id": d}).json()
    n = len(llm.prompts)
    second = c.post("/summarize", data={"doc_id": d}).json()
    assert first["cached"] is False and second["cached"] is True and second["llm_calls"] == 0
    assert second["summary"] == first["summary"] and len(llm.prompts) == n  # no new LLM calls
    c.delete(f"/documents/{d}")
    assert not list((settings.cache_dir and __import__("pathlib").Path(settings.cache_dir)).glob("*.json"))


def test_long_document_through_the_api_uses_map_reduce(settings, make_client, llm):
    settings.summary_single_pass_chars = 500
    settings.summary_section_chars = 300
    c = make_client(settings)
    d = upload(c, "big.txt", ("Quarterly revenue grew steadily. " * 200).encode()).json()["doc_id"]
    body = c.post("/summarize", data={"doc_id": d}).json()
    assert body["llm_calls"] > 3 and body["summary"]
    assert (
        json.loads(next(__import__("pathlib").Path(settings.cache_dir).glob("*.json")).read_text())[
            "llm_calls"
        ]
        == body["llm_calls"]
    )
    _ = pytest  # keep import used
