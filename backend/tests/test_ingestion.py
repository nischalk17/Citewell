import io

import pytest
from docx import Document

from backend.config import Settings
from backend.ingestion import (
    IngestError,
    Page,
    chunk_pages,
    chunk_text,
    extract_pages,
    extract_text,
    ingest,
)
from backend.retrieval import VectorStore

from .conftest import FakeEmbedder


def minimal_pdf(*page_texts: str) -> bytes:
    """A tiny hand-built PDF with one page per argument (each with a text layer)."""
    n = len(page_texts)
    objs: list[str] = ["<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n))
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n} >>")
    font_obj = 3 + 2 * n
    for i, text in enumerate(page_texts):
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents {4 + 2 * i} 0 R "
            f"/Resources << /Font << /F1 {font_obj} 0 R >> >> >>"
        )
        stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET"
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    objs.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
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
    assert extract_pages(str(t)) == [Page(None, "plain text")]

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


def test_pdf_pages_are_numbered_from_one(tmp_path):
    pdf = tmp_path / "m.pdf"
    pdf.write_bytes(minimal_pdf("first page", "second page", "third page"))
    pages = extract_pages(str(pdf))
    assert [p.number for p in pages] == [1, 2, 3]
    assert "second page" in pages[1].text


def test_chunking_respects_size_and_overlap():
    chunks = chunk_text("word " * 500, chunk_size=100, chunk_overlap=20)
    assert len(chunks) > 5 and all(len(c) <= 100 for c in chunks)


def test_chunk_offsets_point_back_into_the_page_text():
    text = "Alpha beta gamma. " * 60 + "The unique needle sentence sits here. " + "Delta epsilon. " * 60
    records = chunk_pages([Page(7, text)], chunk_size=200, chunk_overlap=40)
    assert len(records) > 3
    for r in records:
        assert r.page == 7
        assert text[r.start : r.end] == r.text  # exact provenance
    needle = [r for r in records if "needle" in r.text]
    assert needle and text[needle[0].start : needle[0].end] == needle[0].text


def test_chunks_never_cross_pages_and_blank_pages_are_skipped():
    records = chunk_pages([Page(1, "one " * 100), Page(2, "   "), Page(3, "three " * 100)], 100, 10)
    assert {r.page for r in records} == {1, 3}


def test_ingest_stores_pages_and_returns_counts(store):
    s, vs = store
    r = ingest(minimal_pdf("alpha beta gamma", "delta epsilon"), "n.pdf", vs, s)
    assert r.pages == 2 and r.word_count == 5 and r.chunks_created == 2
    assert {c.page for c in vs.query(r.doc_id, "alpha delta", 5)} == {1, 2}


def test_ingest_txt_has_no_page(store):
    s, vs = store
    r = ingest(b"alpha beta gamma. " * 100, "n.txt", vs, s)
    assert r.chunks_created > 1 and r.word_count == 300
    assert all(c.page is None for c in vs.query(r.doc_id, "alpha", 3))


def test_stored_text_roundtrips_through_get_text(store):
    s, vs = store
    original = " ".join(f"word{i}" for i in range(400))
    r = ingest(original.encode(), "n.txt", vs, s)
    assert vs.get_text(r.doc_id).split() == original.split()  # nothing lost or duplicated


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
