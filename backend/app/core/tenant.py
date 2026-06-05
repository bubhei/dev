"""Per-request tenant context.

Resolved early (from the request host/subdomain) and refined after auth. The DB
session reads this to set PostgreSQL session variables that drive Row-Level
Security policies (see ``app.core.db`` and the RLS migration).
"""

from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID


@dataclass
class TenantContext:
    # The school the request is scoped to (None on the platform/root host).
    school_id: UUID | None = None
    # True only for authenticated platform super admins. Grants RLS bypass.
    is_superuser: bool = False


_ctx: ContextVar[TenantContext | None] = ContextVar("tenant_context", default=None)


def get_tenant() -> TenantContext:
    return _ctx.get() or TenantContext()


def set_tenant(ctx: TenantContext):
    return _ctx.set(ctx)


def reset_tenant(token) -> None:
    _ctx.reset(token)
