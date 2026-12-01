"""Single source of truth for configuration. Every value is overridable via environment / .env."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # LLM
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_retries: int = 3
    llm_retry_base_seconds: float = 1.0

    # Retrieval / chunking
    chunk_size: int = 600
    chunk_overlap: int = 100
    default_k: int = 3
    max_k: int = 10
    collection_name: str = "citewell"
    chroma_dir: str = str(PROJECT_ROOT / "data" / "chroma")
    cache_dir: str = str(PROJECT_ROOT / "data" / "cache")

    # Abstention gate: if the best retrieved chunk's cosine similarity is below this, the model is
    # not called and the answer is "not present". PROVISIONAL: calibrate on the evaluation set (E2).
    # 0 disables the gate.
    min_relevance: float = 0.2

    # Summarisation: documents longer than `summary_single_pass_chars` are summarised map-reduce.
    summary_single_pass_chars: int = 30_000
    summary_section_chars: int = 20_000
    summary_workers: int = 4
    max_summary_chars: int = 2_000_000

    # Claim verification (opt-in per request)
    max_verify_claims: int = 8

    # Limits
    max_upload_mb: int = 10
    max_question_chars: int = 2_000
    max_translate_chars: int = 20_000

    # HTTP
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Optional shared secret. If set, every endpoint except /health requires `X-API-Key`.
    app_api_key: str = ""
    # Requests per minute per client on endpoints that cost money/CPU. 0 disables.
    rate_limit_per_minute: int = 30

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024
