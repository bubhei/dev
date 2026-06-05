"""Security headers on every response (PRD §3.2, §15.8).

Cross-cutting and request-agnostic, so middleware is the right tool (unlike the
tenant/auth context, which must be request-scoped dependencies). HSTS is only
sent in production (it would pin localhost over HTTPS otherwise). The strict CSP
is skipped for the docs/openapi routes so Swagger UI keeps working in dev.
"""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.config import settings

_DOCS_PATHS = {"/docs", "/redoc"}

_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "X-XSS-Protection": "0",
    "Cross-Origin-Opener-Policy": "same-origin",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        for header, value in _HEADERS.items():
            response.headers.setdefault(header, value)

        path = request.url.path
        is_docs = path in _DOCS_PATHS or path.endswith("/openapi.json")
        if not is_docs:
            response.headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
        if settings.ENVIRONMENT == "production":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload"
            )
        return response
