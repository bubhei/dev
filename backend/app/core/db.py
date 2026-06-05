"""Async database engine, session factory, and the RLS-aware request session.

Tenant isolation is enforced in PostgreSQL via Row-Level Security. Every
tenant-scoped table has a policy keyed on two session variables:

    app.current_school_id   -- the request's school (uuid, or empty)
    app.is_superuser        -- 'on' for platform super admins, else 'off'

``get_db`` resolves the tenant from the request host, opens a transaction, and
sets these with ``set_config(..., true)`` (transaction-local, so values never
leak across pooled connections), then commits on success. Because the API
connects as a NOSUPERUSER/NOBYPASSRLS role, these policies are actually
enforced — application bugs cannot cross tenants.
"""

from collections.abc import AsyncGenerator

from fastapi import Request
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.audit_context import AuditContext, set_audit_context
from app.core.config import settings
from app.core.tenant import TenantContext, get_tenant, set_tenant


class Base(DeclarativeBase):
    pass


engine = create_async_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# Host labels that never denote a tenant subdomain.
_RESERVED_SUBDOMAINS = {"www", "api", "app", "platform", "admin", "localhost", ""}


async def _resolve_tenant(request: Request, session: AsyncSession) -> TenantContext:
    """Map the request host (or X-Tenant-Subdomain dev header) to a school."""
    from app.models.school import School  # local import avoids a model<->db cycle

    sub = request.headers.get("x-tenant-subdomain")
    if not sub:
        host = request.headers.get("host", "").split(":")[0]
        labels = host.split(".")
        if len(labels) >= 2 and labels[0] not in _RESERVED_SUBDOMAINS:
            sub = labels[0]
    if not sub:
        return TenantContext()  # platform / root host

    school = await session.scalar(
        select(School).where(School.subdomain == sub, School.deleted_at.is_(None))
    )
    return TenantContext(school_id=school.id) if school else TenantContext()


async def apply_tenant_guc(session: AsyncSession) -> None:
    """Set transaction-local RLS variables from the current tenant context.

    Safe to call again mid-request: the auth layer re-applies it once a request
    is confirmed to come from a platform super admin (RLS bypass).
    """
    ctx = get_tenant()
    school = str(ctx.school_id) if ctx.school_id else ""
    await session.execute(
        text("SELECT set_config('app.current_school_id', :sid, true)"), {"sid": school}
    )
    await session.execute(
        text("SELECT set_config('app.is_superuser', :su, true)"),
        {"su": "on" if ctx.is_superuser else "off"},
    )


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: a tenant-resolved, RLS-scoped session."""
    async with SessionLocal() as session:
        # Resolve tenant against the schools table (a global, non-RLS table)
        # before any tenant-scoped query runs.
        ctx = await _resolve_tenant(request, session)
        set_tenant(ctx)
        set_audit_context(
            AuditContext(
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )
        )
        await apply_tenant_guc(session)
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
