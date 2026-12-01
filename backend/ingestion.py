"""Turn uploaded bytes into stored chunks with provenance. Blocking; call from a worker thread."""

import logging
import os
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from .config import Settings
from .retrieval import ChunkRecord, VectorStore

logger = logging.getLogger("citewell.ingestion")

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class IngestError(ValueError):
    """The upload could not be turned into text. The message is safe to show the user."""


@dataclass(frozen=True)
class Page:
    number: int | None  # 1-based for PDFs; None for formats without pages
    text: str


@dataclass(frozen=True)
class IngestResult:
    doc_id: str
    filename: str
    chunks_created: int
    word_count: int
    pages: int


def extract_pages(path: str) -> list[Page]:
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(path)
        # extract_text() can return None/"" for pages without a text layer
        return [Page(i, page.extract_text() or "") for i, page in enumerate(reader.pages, start=1)]
    if ext == ".docx":
        return [Page(None, "\n".join(p.text for p in Document(path).paragraphs))]
    if ext == ".txt":
        with open(path, encoding="utf-8", errors="replace") as f:
            return [Page(None, f.read())]
    raise IngestError("Unsupported file format. Only pdf, docx and txt are accepted.")


def extract_text(path: str) -> str:
    return "\n".join(p.text for p in extract_pages(path))


def chunk_pages(pages: list[Page], chunk_size: int, chunk_overlap: int) -> list[ChunkRecord]:
    """Chunk each page separately so every chunk has exactly one page and exact offsets.

    Trade-off: text that spans a page break is never in one chunk.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap, add_start_index=True
    )
    records: list[ChunkRecord] = []
    for page in pages:
        if not page.text.strip():
            continue
        for doc in splitter.create_documents([page.text]):
            start = doc.metadata["start_index"]
            records.append(ChunkRecord(doc.page_content, page.number, start, start + len(doc.page_content)))
    return records


def chunk_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    return [c.text for c in chunk_pages([Page(None, text)], chunk_size, chunk_overlap)]


def ingest(data: bytes, filename: str, store: VectorStore, settings: Settings) -> IngestResult:
    """Parse, chunk, embed and store one upload.

    The client filename is only used for display and for its (already validated) extension;
    it is never used as a filesystem path.
    """
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise IngestError("Only .pdf, .docx and .txt files are accepted.")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        pages = extract_pages(tmp_path)
    except IngestError:
        raise
    except Exception as exc:
        logger.exception("Failed to parse upload")
        raise IngestError("Could not read this file. It may be corrupt.") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not any(p.text.strip() for p in pages):
        raise IngestError("No text could be extracted (scanned/image-only documents are not supported yet).")

    chunks = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
    doc_id = uuid.uuid4().hex
    store.add_document(doc_id, filename, chunks)
    words = sum(len(p.text.split()) for p in pages)
    return IngestResult(doc_id, filename, len(chunks), words, len(pages))
