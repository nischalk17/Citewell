import pytest

from backend.security import RateLimiter

from .conftest import upload


def test_rate_limiter_window():
    now = [0.0]
    rl = RateLimiter(2, window_seconds=60, clock=lambda: now[0])
    assert rl.check("a") is None and rl.check("a") is None
    assert rl.check("a") == pytest.approx(60)
    assert rl.check("b") is None  # separate client
    now[0] = 61
    assert rl.check("a") is None  # window slid
    assert RateLimiter(0).check("a") is None  # disabled


def test_rate_limit_enforced_over_http(settings, make_client):
    settings.rate_limit_per_minute = 2
    c = make_client(settings)
    assert c.post("/translate", data={"text": "a"}).status_code == 200
    assert c.post("/translate", data={"text": "a"}).status_code == 200
    r = c.post("/translate", data={"text": "a"})
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1
    assert c.get("/health").status_code == 200  # health is never limited


def test_api_key_required_when_configured(settings, make_client):
    settings.app_api_key = "s3cret"
    c = make_client(settings)
    assert c.get("/health").status_code == 200
    assert upload(c, "a.txt", b"hello there " * 5).status_code == 401
    assert upload(c, "a.txt", b"hello there " * 5, headers={"X-API-Key": "wrong"}).status_code == 401
    assert upload(c, "a.txt", b"hello there " * 5, headers={"X-API-Key": "s3cret"}).status_code == 200
    assert c.delete("/documents/x").status_code == 401


def test_no_key_required_by_default(client):
    assert upload(client, "a.txt", b"hello there " * 5).status_code == 200
