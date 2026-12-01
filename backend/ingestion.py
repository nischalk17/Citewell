"""Turn uploaded bytes into stored chunks. Blocking; call from a worker thread."""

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
from .retrieval import VectorStore

logger = logging.getLogger("citewell.ingestion")

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class IngestError(ValueError):
    """The upload could not be turned into text. The message is safe to show the user."""


@dataclass(frozen=True)
class IngestResult:
    doc_id: str
    filename: str
    chunks_created: int
    word_count: int


def extract_text(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(path)
        # extract_text() can return None/"" for pages without a text layer
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if ext == ".docx":
        return "\n".join(p.text for p in Document(path).paragraphs)
    if ext == ".txt":
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    raise IngestError("Unsupported file format. Only pdf, docx and txt are accepted.")


def chunk_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return splitter.split_text(text)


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
        text = extract_text(tmp_path)
    except IngestError:
        raise
    except Exception as exc:
        logger.exception("Failed to parse upload")
        raise IngestError("Could not read this file. It may be corrupt.") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not text.strip():
        raise IngestError("No text could be extracted (scanned/image-only documents are not supported yet).")

    chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    doc_id = uuid.uuid4().hex
    store.add_document(doc_id, filename, chunks)
    return IngestResult(doc_id, filename, len(chunks), len(text.split()))
