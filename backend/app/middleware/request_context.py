"""Request ID + structured access logging (PRD §4.2 centralized logging).

Assigns/propagates an ``X-Request-ID`` and emits one access line per request
(method, path, status, latency). Tenant/actor are intentionally not read here —
they live in request-scoped contextvars set by dependencies inside the route,
which a middleware task can't reliably observe; the audit log captures those.
"""

import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.logging import logger


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.perf_counter() - start) * 1000
            logger.exception(
                "request error %s %s id=%s %.1fms",
                request.method,
                request.url.path,
                request_id,
                duration_ms,
            )
            raise
        duration_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s %s %.1fms id=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response
