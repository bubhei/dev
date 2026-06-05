"""Tests for cross-cutting middleware: security headers, request id, rate limit."""

import pytest

from app.core.config import settings
from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"


async def test_security_headers_and_request_id(client):
    resp = await client.get(f"{API}/health")
    assert resp.status_code == 200
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["referrer-policy"] == "no-referrer"
    assert "content-security-policy" in resp.headers
    assert resp.headers.get("x-request-id")  # assigned when absent


async def test_request_id_is_propagated(client):
    resp = await client.get(f"{API}/health", headers={"X-Request-ID": "abc-123"})
    assert resp.headers["x-request-id"] == "abc-123"


async def test_rate_limit_returns_429(client, monkeypatch):
    # Enable the limiter with a tiny auth limit just for this test.
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MIN", 3)

    statuses = []
    for _ in range(6):
        r = await client.post(
            f"{API}/auth/login", json={"email": "x@bioattend.io", "password": "nope"}
        )
        statuses.append(r.status_code)

    assert 429 in statuses  # throttled after the limit
    # a non-limited path is unaffected
    assert (await client.get(f"{API}/health")).status_code == 200
