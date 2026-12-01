"""Vector store: persistence, per-document scoping, provenance and similarity search."""

from dataclasses import dataclass

import chromadb

from .config import Settings
from .embedding import Embedder


class EmbedderMismatch(RuntimeError):
    """The persisted collection was built with a different embedder."""


@dataclass(frozen=True)
class ChunkRecord:
    """A chunk plus where it came from. `page` is None for formats without pages (txt, docx).

    `start`/`end` are character offsets into that page's (or the document's) extracted text.
    """

    text: str
    page: int | None
    start: int
    end: int


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    chunk_index: int
    score: float  # cosine similarity in [-1, 1]; higher is closer
    page: int | None = None
    start: int = 0
    end: int = 0


class VectorStore:
    def __init__(self, settings: Settings, embedder: Embedder):
        self.embedder = embedder
        self._client = chromadb.PersistentClient(path=settings.chroma_dir)
        self._collection = self._client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine", "embedder": embedder.name},
            embedding_function=None,
        )
        stored = (self._collection.metadata or {}).get("embedder")
        if stored != embedder.name:
            raise EmbedderMismatch(
                f"Collection was built with embedder {stored!r} but {embedder.name!r} is configured. "
                "Use a different CHROMA_DIR/COLLECTION_NAME or re-ingest your documents."
            )

    def add_document(self, doc_id: str, filename: str, chunks: list[ChunkRecord]) -> None:
        texts = [c.text for c in chunks]
        self._collection.add(
            ids=[f"{doc_id}:{i}" for i in range(len(chunks))],
            documents=texts,
            embeddings=self.embedder.embed(texts),
            metadatas=[
                {
                    "doc_id": doc_id,
                    "chunk_index": i,
                    "filename": filename,
                    "page": c.page or 0,  # Chroma metadata cannot hold None; 0 means "no pages"
                    "start": c.start,
                    "end": c.end,
                }
                for i, c in enumerate(chunks)
            ],
        )

    def query(self, doc_id: str, question: str, k: int) -> list[RetrievedChunk]:
        res = self._collection.query(
            query_embeddings=self.embedder.embed([question]),
            n_results=k,
            where={"doc_id": doc_id},
        )
        if not res["documents"] or not res["documents"][0]:
            return []
        return [
            RetrievedChunk(
                text=doc,
                chunk_index=meta["chunk_index"],
                score=1.0 - dist,
                page=meta.get("page") or None,  # .get: data stored before M3 has no provenance
                start=meta.get("start", 0),
                end=meta.get("end", 0),
            )
            for doc, meta, dist in zip(
                res["documents"][0], res["metadatas"][0], res["distances"][0], strict=True
            )
        ]

    def get_text(self, doc_id: str) -> str | None:
        """Document text in original order with chunk overlap removed, or None if unknown."""
        data = self._collection.get(where={"doc_id": doc_id}, include=["documents", "metadatas"])
        if not data["ids"]:
            return None
        ordered = sorted(
            zip(data["metadatas"], data["documents"], strict=True), key=lambda x: x[0]["chunk_index"]
        )
        pieces: list[str] = []
        prev_page, prev_end = None, 0
        for meta, text in ordered:
            page, start, end = meta.get("page", 0), meta.get("start", 0), meta.get("end", 0)
            same_page = page == prev_page
            if same_page and start < prev_end:
                text = text[prev_end - start :]  # drop the part already emitted
            if text:
                pieces.append(text)
            prev_end = max(end, prev_end) if same_page else end
            prev_page = page
        return "\n".join(pieces)

    def has(self, doc_id: str) -> bool:
        return bool(self._collection.get(where={"doc_id": doc_id}, limit=1)["ids"])

    def delete(self, doc_id: str) -> bool:
        if not self.has(doc_id):
            return False
        self._collection.delete(where={"doc_id": doc_id})
        return True
