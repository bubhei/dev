"""Redis-backed fixed-window rate limiting (PRD §3.2: rate limiting + IP throttling).

Throttles per client IP on the sensitive prefixes — auth (brute-force) and the
device gateway (chatty). Limits and the on/off switch are read per request from
settings, so they can be tuned (or disabled in tests) without a restart. Fails
*open*: if Redis is unavailable the request is allowed rather than blocked.
"""

import time

from redis import asyncio as aioredis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import settings
from app.core.logging import logger

_WINDOW_SECONDS = 60


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self._redis: aioredis.Redis | None = None

    def _redis_client(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        return self._redis

    def _limit_for(self, path: str) -> tuple[str, int] | None:
        prefix = settings.API_V1_PREFIX
        if path.startswith(f"{prefix}/auth"):
            return "auth", settings.RATE_LIMIT_AUTH_PER_MIN
        if path.startswith(f"{prefix}/gateway"):
            return "gateway", settings.RATE_LIMIT_GATEWAY_PER_MIN
        return None

    async def dispatch(self, request: Request, call_next):
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)
        bucket_limit = self._limit_for(request.url.path)
        if bucket_limit is None:
            return await call_next(request)
        bucket, limit = bucket_limit

        ip = request.client.host if request.client else "unknown"
        window = int(time.time() // _WINDOW_SECONDS)
        key = f"rl:{bucket}:{ip}:{window}"

        try:
            redis = self._redis_client()
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, _WINDOW_SECONDS)
        except Exception:  # fail open — never block on a limiter outage
            logger.warning("rate limiter unavailable; allowing request to %s", request.url.path)
            return await call_next(request)

        if count > limit:
            retry_after = _WINDOW_SECONDS - int(time.time()) % _WINDOW_SECONDS
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please slow down."},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
