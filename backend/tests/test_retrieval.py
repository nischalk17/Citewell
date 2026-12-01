import pytest

from backend.config import Settings
from backend.retrieval import ChunkRecord, EmbedderMismatch, VectorStore

from .conftest import FakeEmbedder


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, chroma_dir=str(tmp_path / "c"))


def recs(*texts, page=None):
    out, pos = [], 0
    for t in texts:
        out.append(ChunkRecord(t, page, pos, pos + len(t)))
        pos += len(t) + 1
    return out


def test_query_is_scoped_and_ranked(settings):
    vs = VectorStore(settings, FakeEmbedder())
    vs.add_document("A", "a.txt", recs("zebras graze on the savanna", "cats sleep all day"))
    vs.add_document("B", "b.txt", recs("zebras zebras zebras"))
    res = vs.query("A", "zebras savanna", k=2)
    assert [c.chunk_index for c in res][0] == 0
    assert all("zebras zebras" not in c.text for c in res)
    assert res[0].score >= res[1].score


def test_query_returns_provenance(settings):
    vs = VectorStore(settings, FakeEmbedder())
    vs.add_document("A", "a.pdf", [ChunkRecord("alpha beta", 3, 10, 20), ChunkRecord("gamma", None, 0, 5)])
    top = vs.query("A", "alpha beta", 2)
    by_text = {c.text: c for c in top}
    assert (by_text["alpha beta"].page, by_text["alpha beta"].start, by_text["alpha beta"].end) == (3, 10, 20)
    assert by_text["gamma"].page is None


def test_query_unknown_doc_returns_empty(settings):
    assert VectorStore(settings, FakeEmbedder()).query("nope", "q", 3) == []


def test_get_text_preserves_order(settings):
    vs = VectorStore(settings, FakeEmbedder())
    vs.add_document("A", "a.txt", recs(*[f"chunk{i}" for i in range(12)]))
    assert vs.get_text("A").split("\n") == [f"chunk{i}" for i in range(12)]
    assert vs.get_text("missing") is None


def test_get_text_removes_overlap(settings):
    vs = VectorStore(settings, FakeEmbedder())
    # "0123456789" split into overlapping chunks [0:6] and [4:10]; page 1, then a new page.
    vs.add_document(
        "A",
        "a.pdf",
        [
            ChunkRecord("012345", 1, 0, 6),
            ChunkRecord("456789", 1, 4, 10),
            ChunkRecord("abc", 2, 0, 3),
        ],
    )
    assert vs.get_text("A") == "012345\n6789\nabc"


def test_data_survives_restart(settings):
    VectorStore(settings, FakeEmbedder()).add_document("A", "a.txt", recs("persist me"))
    reopened = VectorStore(settings, FakeEmbedder())
    assert reopened.get_text("A") == "persist me"
    assert reopened.query("A", "persist", 1)[0].text == "persist me"


def test_delete(settings):
    vs = VectorStore(settings, FakeEmbedder())
    vs.add_document("A", "a.txt", recs("x y z"))
    assert vs.delete("A") is True and vs.has("A") is False
    assert vs.delete("A") is False


def test_embedder_mismatch_is_detected(settings):
    VectorStore(settings, FakeEmbedder())

    class Other(FakeEmbedder):
        name = "other-model"

    with pytest.raises(EmbedderMismatch):
        VectorStore(settings, Other())


def test_legacy_chunks_without_provenance_still_work(settings):
    """Data stored by an earlier version has no page/start/end metadata."""
    vs = VectorStore(settings, FakeEmbedder())
    vs._collection.add(
        ids=["L:0", "L:1"],
        documents=["old chunk one", "old chunk two"],
        embeddings=FakeEmbedder().embed(["old chunk one", "old chunk two"]),
        metadatas=[{"doc_id": "L", "chunk_index": i, "filename": "old.txt"} for i in range(2)],
    )
    got = vs.query("L", "old chunk one", 2)
    assert got[0].page is None and got[0].start == 0
    assert vs.get_text("L") == "old chunk one\nold chunk two"
