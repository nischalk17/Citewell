import io

import pytest
from docx import Document

from backend.config import Settings
from backend.ingestion import IngestError, chunk_text, extract_text, ingest
from backend.retrieval import VectorStore

from .conftest import FakeEmbedder


def minimal_pdf(text: str) -> bytes:
    """A tiny hand-built single-page PDF with a text layer."""
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        None,
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET"
    objs[3] = f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


@pytest.fixture
def store(tmp_path):
    s = Settings(_env_file=None, chroma_dir=str(tmp_path / "c"))
    return s, VectorStore(s, FakeEmbedder())


def test_extract_txt_docx_pdf(tmp_path):
    t = tmp_path / "a.txt"
    t.write_text("plain text", encoding="utf-8")
    assert extract_text(str(t)) == "plain text"

    buf = io.BytesIO()
    d = Document()
    d.add_paragraph("first")
    d.add_paragraph("second")
    d.save(buf)
    p = tmp_path / "a.docx"
    p.write_bytes(buf.getvalue())
    assert extract_text(str(p)) == "first\nsecond"

    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(minimal_pdf("Hello PDF world"))
    assert "Hello PDF world" in extract_text(str(pdf))

    with pytest.raises(IngestError):
        extract_text(str(tmp_path / "a.exe"))


def test_chunking_respects_size_and_overlap():
    chunks = chunk_text("word " * 500, chunk_size=100, chunk_overlap=20)
    assert len(chunks) > 5 and all(len(c) <= 100 for c in chunks)


def test_ingest_stores_and_returns_counts(store):
    s, vs = store
    r = ingest(b"alpha beta gamma. " * 100, "n.txt", vs, s)
    assert r.chunks_created > 1 and r.word_count == 300 and r.filename == "n.txt"
    assert vs.has(r.doc_id)


def test_ingest_pdf_end_to_end(store):
    s, vs = store
    r = ingest(minimal_pdf("The quick brown fox"), "f.pdf", vs, s)
    assert "quick brown fox" in vs.get_text(r.doc_id)


def test_ingest_rejects_bad_input(store):
    s, vs = store
    with pytest.raises(IngestError, match="accepted"):
        ingest(b"x", "a.exe", vs, s)
    with pytest.raises(IngestError, match="corrupt"):
        ingest(b"garbage", "a.pdf", vs, s)
    with pytest.raises(IngestError, match="No text"):
        ingest(b"   \n", "a.txt", vs, s)


def test_scanned_pdf_without_text_layer_is_rejected(store):
    s, vs = store
    with pytest.raises(IngestError, match="No text"):
        ingest(minimal_pdf(""), "scan.pdf", vs, s)


def test_temp_files_are_removed_even_on_failure(store, monkeypatch):
    import tempfile
    from pathlib import Path

    s, vs = store
    created = []
    real = tempfile.NamedTemporaryFile

    def spy(*a, **k):
        f = real(*a, **k)
        created.append(f.name)
        return f

    monkeypatch.setattr("backend.ingestion.tempfile.NamedTemporaryFile", spy)
    with pytest.raises(IngestError):
        ingest(b"garbage", "a.pdf", vs, s)
    ingest(b"fine text " * 10, "ok.txt", vs, s)
    assert created and not any(Path(p).exists() for p in created)
