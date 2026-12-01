"""Shared fixtures. Fakes make the whole suite offline, key-free and fast."""

import hashlib
import math

import pytest
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.config import Settings


class FakeEmbedder:
    """Deterministic bag-of-words hashing embedder (64 dims). Similar words -> similar vectors."""

    name = "fake-hash-64"

    def embed(self, texts):
        out = []
        for t in texts:
            v = [0.0] * 64
            for w in t.lower().split():
                v[int(hashlib.md5(w.strip(".,!?").encode()).hexdigest(), 16) % 64] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out


class FakeLLM:
    """Records every prompt and returns a canned answer (or whatever `reply_fn` decides)."""

    def __init__(self, reply="FAKE-ANSWER"):
        self.reply = reply
        self.reply_fn = None
        self.prompts: list[str] = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        return self.reply_fn(prompt) if self.reply_fn else self.reply


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        chroma_dir=str(tmp_path / "chroma"),
        cache_dir=str(tmp_path / "cache"),
        rate_limit_per_minute=0,
        app_api_key="",
        gemini_api_key="test",
        min_relevance=0.0,  # gate tests turn it on explicitly
    )


@pytest.fixture
def llm():
    return FakeLLM()


@pytest.fixture
def make_client(llm):
    def _make(settings, **kw):
        return TestClient(create_app(settings, llm=llm, embedder=FakeEmbedder(), **kw))

    return _make


@pytest.fixture
def client(settings, make_client):
    return make_client(settings)


def upload(client, name, content, ctype="text/plain", **kw):
    return client.post("/upload", files={"file": (name, content, ctype)}, **kw)
