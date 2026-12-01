import pytest
from google.genai import errors

from backend.llm import GeminiLLM, LLMError, LLMNotConfigured, LLMUnavailable


class FakeModels:
    def __init__(self, failures, code=503):
        self.calls, self.failures, self.code = 0, failures, code

    def generate_content(self, model, contents):
        self.calls += 1
        if self.calls <= self.failures:
            raise errors.APIError(self.code, {"error": {"message": "x"}})
        return type("R", (), {"text": " ok "})()


def make(models, retries=3):
    llm = GeminiLLM("key", "m", retries=retries, retry_base_seconds=0)
    llm._client = type("C", (), {"models": models})()
    return llm


def test_retries_transient_then_succeeds():
    m = FakeModels(failures=2)
    assert make(m).generate("hi") == "ok"
    assert m.calls == 3


def test_gives_unavailable_after_retries_exhausted():
    m = FakeModels(failures=99)
    with pytest.raises(LLMUnavailable):
        make(m).generate("hi")
    assert m.calls == 4


def test_non_transient_error_is_not_retried():
    m = FakeModels(failures=99, code=404)
    with pytest.raises(LLMError) as e:
        make(m).generate("hi")
    assert not isinstance(e.value, LLMUnavailable) and m.calls == 1


def test_rate_limit_429_is_retried():
    m = FakeModels(failures=1, code=429)
    assert make(m).generate("hi") == "ok"


def test_missing_key():
    with pytest.raises(LLMNotConfigured):
        GeminiLLM("", "m").generate("hi")
