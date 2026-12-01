import pytest

from backend.config import Settings
from backend.retrieval import EmbedderMismatch, VectorStore

from .conftest import FakeEmbedder


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, chroma_dir=str(tmp_path / "c"))


def test_query_is_scoped_and_ranked(settings):
    vs = VectorStore(settings, FakeEmbedder())
    vs.add_document("A", "a.txt", ["zebras graze on the savanna", "cats sleep all day"])
    vs.add_document("B", "b.txt", ["zebras zebras zebras"])
    res = vs.query("A", "zebras savanna", k=2)
    assert [c.chunk_index for c in res][0] == 0
    assert all("zebras zebras" not in c.text for c in res)
    assert res[0].score >= res[1].score


def test_query_unknown_doc_returns_empty(settings):
    assert VectorStore(settings, FakeEmbedder()).query("nope", "q", 3) == []


def test_get_text_preserves_order(settings):
    vs = VectorStore(settings, FakeEmbedder())
    vs.add_document("A", "a.txt", [f"chunk{i}" for i in range(12)])
    assert vs.get_text("A").split("\n") == [f"chunk{i}" for i in range(12)]
    assert vs.get_text("missing") is None


def test_data_survives_restart(settings):
    VectorStore(settings, FakeEmbedder()).add_document("A", "a.txt", ["persist me"])
    reopened = VectorStore(settings, FakeEmbedder())
    assert reopened.get_text("A") == "persist me"
    assert reopened.query("A", "persist", 1)[0].text == "persist me"


def test_delete(settings):
    vs = VectorStore(settings, FakeEmbedder())
    vs.add_document("A", "a.txt", ["x y z"])
    assert vs.delete("A") is True and vs.has("A") is False
    assert vs.delete("A") is False


def test_embedder_mismatch_is_detected(settings):
    VectorStore(settings, FakeEmbedder())

    class Other(FakeEmbedder):
        name = "other-model"

    with pytest.raises(EmbedderMismatch):
        VectorStore(settings, Other())
