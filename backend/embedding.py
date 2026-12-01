"""Embedder interface. Embeddings are computed here, not inside Chroma, so models are swappable."""

from typing import Protocol


class Embedder(Protocol):
    name: str  # recorded in the collection; a mismatch on startup is an error

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class DefaultEmbedder:
    """Chroma's bundled ONNX all-MiniLM-L6-v2 (English). Downloads the model on first use."""

    name = "chroma-default-all-MiniLM-L6-v2"

    def __init__(self):
        self._fn = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self._fn is None:
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

            self._fn = DefaultEmbeddingFunction()
        return [[float(x) for x in v] for v in self._fn(texts)]
