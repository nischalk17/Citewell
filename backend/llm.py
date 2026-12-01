"""LLM interface and the Gemini implementation. No HTTP concepts live here."""

import logging
import time
from typing import Protocol

from google import genai
from google.genai import errors as genai_errors

logger = logging.getLogger("citewell.llm")


class LLMError(Exception):
    """The model call failed."""


class LLMUnavailable(LLMError):
    """Transient failure (rate limit / overload) that persisted after retries."""


class LLMNotConfigured(LLMError):
    """No API key available."""


class LLM(Protocol):
    def generate(self, prompt: str) -> str: ...


def is_transient(exc: Exception) -> bool:
    """Rate limits (429) and server-side errors (5xx) are worth retrying."""
    if not isinstance(exc, genai_errors.APIError):
        return False
    code = exc.code or 0
    return code == 429 or code >= 500


class GeminiLLM:
    def __init__(self, api_key: str, model: str, retries: int = 3, retry_base_seconds: float = 1.0):
        self.api_key = api_key
        self.model = model
        self.retries = retries
        self.retry_base_seconds = retry_base_seconds
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self.api_key:
                raise LLMNotConfigured("GEMINI_API_KEY is not configured on the server.")
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def generate(self, prompt: str) -> str:
        client = self._get_client()
        for attempt in range(self.retries + 1):
            try:
                response = client.models.generate_content(model=self.model, contents=prompt)
                return (response.text or "").strip()
            except Exception as exc:
                transient = is_transient(exc)
                if transient and attempt < self.retries:
                    delay = self.retry_base_seconds * 2**attempt
                    logger.warning("Transient LLM error (%s); retrying in %.1fs", exc, delay)
                    time.sleep(delay)
                    continue
                logger.exception("LLM request failed")
                if transient:
                    raise LLMUnavailable(str(exc)) from exc
                raise LLMError(str(exc)) from exc
        raise LLMError("unreachable")  # pragma: no cover
