"""Test fixtures.

Integration tests need a running, migrated, seeded PostgreSQL (the one from
`docker compose up` works). If the runtime DB isn't reachable, those tests are
skipped so the pure-unit suite still runs anywhere.
"""

import asyncio

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.db import engine
from app.main import app

# The whole suite shares one client IP; a per-IP limiter would trip across the
# many logins. Disable it globally here; the dedicated middleware test re-enables
# it with a tiny limit to assert 429s.
settings.RATE_LIMIT_ENABLED = False


def _db_reachable() -> bool:
    """Probe the DB with a throwaway NullPool engine so we never seed the app
    engine's pool from this (collection-time) event loop."""

    async def _check() -> bool:
        probe = create_async_engine(settings.database_url, poolclass=NullPool)
        try:
            async with probe.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False
        finally:
            await probe.dispose()

    return asyncio.run(_check())


requires_db = pytest.mark.skipif(not _db_reachable(), reason="runtime database not reachable")


@pytest_asyncio.fixture
async def client():
    # Each test runs in its own event loop; dispose the shared engine so all
    # connections are created (and closed) within the active loop.
    await engine.dispose()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://platform.local") as c:
        yield c
    await engine.dispose()


@pytest.fixture
def superadmin_creds() -> dict[str, str]:
    return {"email": settings.SUPERADMIN_EMAIL, "password": settings.SUPERADMIN_PASSWORD}
