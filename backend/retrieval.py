"""Vector store: persistence, per-document scoping and similarity search."""

from dataclasses import dataclass

import chromadb

from .config import Settings
from .embedding import Embedder


class EmbedderMismatch(RuntimeError):
    """The persisted collection was built with a different embedder."""


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    chunk_index: int
    score: float  # cosine similarity in [-1, 1]; higher is closer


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

    def add_document(self, doc_id: str, filename: str, chunks: list[str]) -> None:
        self._collection.add(
            ids=[f"{doc_id}:{i}" for i in range(len(chunks))],
            documents=chunks,
            embeddings=self.embedder.embed(chunks),
            metadatas=[
                {"doc_id": doc_id, "chunk_index": i, "filename": filename} for i in range(len(chunks))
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
            RetrievedChunk(text=doc, chunk_index=meta["chunk_index"], score=1.0 - dist)
            for doc, meta, dist in zip(
                res["documents"][0], res["metadatas"][0], res["distances"][0], strict=True
            )
        ]

    def get_text(self, doc_id: str) -> str | None:
        """Full document text in original order, or None if the document is unknown."""
        data = self._collection.get(where={"doc_id": doc_id}, include=["documents", "metadatas"])
        if not data["ids"]:
            return None
        ordered = sorted(
            zip(data["metadatas"], data["documents"], strict=True), key=lambda x: x[0]["chunk_index"]
        )
        return "\n".join(doc for _, doc in ordered)

    def has(self, doc_id: str) -> bool:
        return bool(self._collection.get(where={"doc_id": doc_id}, limit=1)["ids"])

    def delete(self, doc_id: str) -> bool:
        if not self.has(doc_id):
            return False
        self._collection.delete(where={"doc_id": doc_id})
        return True
