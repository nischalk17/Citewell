"""Optional shared-secret auth and an in-memory rate limiter."""

import hmac
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


def client_key(request: Request) -> str:
    return request.headers.get("x-api-key") or (request.client.host if request.client else "unknown")


class RateLimiter:
    """Sliding-window limiter. Per-process memory only: fine for one worker, not for a cluster."""

    def __init__(self, per_minute: int, window_seconds: float = 60.0, clock=time.monotonic):
        self.per_minute = per_minute
        self.window = window_seconds
        self.clock = clock
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> float | None:
        """Return None if allowed, else the seconds until the next request would be allowed."""
        if self.per_minute <= 0:
            return None
        now = self.clock()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.per_minute:
                return self.window - (now - hits[0])
            hits.append(now)
            return None


def make_auth_dependency(expected_key: str):
    def require_api_key(request: Request) -> None:
        if not expected_key:
            return
        supplied = request.headers.get("x-api-key", "")
        if not hmac.compare_digest(supplied.encode(), expected_key.encode()):
            raise HTTPException(status_code=401, detail="Missing or invalid API key.")

    return require_api_key


def make_rate_limit_dependency(limiter: RateLimiter):
    def rate_limit(request: Request) -> None:
        retry_after = limiter.check(client_key(request))
        if retry_after is not None:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please slow down.",
                headers={"Retry-After": str(int(retry_after) + 1)},
            )

    return rate_limit
