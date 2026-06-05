"""Background jobs — the async cores behind the Celery tasks.

Each job builds its own NullPool engine (so a task run is fully isolated to one
event loop) and iterates schools, setting the per-school tenant context so RLS
scopes each unit of work correctly — the same isolation the request path uses.
These are plain coroutines and are unit-testable without a broker.
"""

import logging
from contextlib import asynccontextmanager
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.db import apply_tenant_guc
from app.core.tenant import TenantContext, set_tenant
from app.models.school import School, SchoolStatus
from app.models.subscription import Subscription, SubscriptionStatus
from app.services import attendance as attendance_service
from app.services import notification as notification_service

logger = logging.getLogger("app.jobs")


def _make_engine():
    return create_async_engine(settings.database_url, poolclass=NullPool, future=True)


@asynccontextmanager
async def _tenant_session(maker, school_id, *, superuser: bool = False):
    async with maker() as session:
        set_tenant(TenantContext(school_id=school_id, is_superuser=superuser))
        await apply_tenant_guc(session)
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def _active_school_ids(maker) -> list:
    async with _tenant_session(maker, None, superuser=True) as s:
        rows = await s.scalars(
            select(School.id).where(
                School.status == SchoolStatus.active, School.deleted_at.is_(None)
            )
        )
        return list(rows)


# ----------------------------------------------------- jobs
async def process_all_events() -> int:
    """Resolve buffered device events into attendance logs, all schools."""
    engine = _make_engine()
    maker = async_sessionmaker(engine, expire_on_commit=False)
    created = 0
    try:
        for sid in await _active_school_ids(maker):
            # Isolate each tenant: one school's failure must not abort the batch.
            try:
                async with _tenant_session(maker, sid) as s:
                    result = await attendance_service.process_pending_events(s, school_id=sid)
                    created += result.logs_created
            except Exception:
                logger.exception("process_all_events failed for school %s", sid)
    finally:
        await engine.dispose()
    return created


async def dispatch_all() -> int:
    """Send pending notifications for all schools (the 5-minute batch)."""
    engine = _make_engine()
    maker = async_sessionmaker(engine, expire_on_commit=False)
    sent = 0
    try:
        for sid in await _active_school_ids(maker):
            try:
                async with _tenant_session(maker, sid) as s:
                    result = await notification_service.dispatch_pending(s, school_id=sid)
                    sent += result.sent
            except Exception:
                logger.exception("dispatch_all failed for school %s", sid)
    finally:
        await engine.dispose()
    return sent


async def sweep_all_due() -> int:
    """Run the absence sweep for sessions whose window has closed today.

    The sweep itself skips weekends/holidays and is idempotent, so re-running is
    safe; here we only avoid sweeping before a session's window closes.
    """
    engine = _make_engine()
    maker = async_sessionmaker(engine, expire_on_commit=False)
    marked = 0
    try:
        for sid in await _active_school_ids(maker):
            try:
                async with _tenant_session(maker, sid) as s:
                    school = await s.get(School, sid)
                    tz = ZoneInfo(school.timezone) if school else ZoneInfo("UTC")
                    now = datetime.now(tz)
                    today = now.date()
                    for sess in await attendance_service.list_sessions(s):
                        if not sess.is_active or now.time() <= sess.end_time:
                            continue
                        result = await attendance_service.sweep_session(
                            s, school_id=sid, session_id=sess.id, day=today
                        )
                        marked += result.marked_absent
            except Exception:
                logger.exception("sweep_all_due failed for school %s", sid)
    finally:
        await engine.dispose()
    return marked


async def expire_subscriptions() -> int:
    """Expire lapsed subscriptions and suspend their schools."""
    engine = _make_engine()
    maker = async_sessionmaker(engine, expire_on_commit=False)
    expired = 0
    try:
        async with _tenant_session(maker, None, superuser=True) as s:
            today = date.today()
            subs = await s.scalars(
                select(Subscription).where(
                    Subscription.status == SubscriptionStatus.active,
                    Subscription.end_date < today,
                )
            )
            for sub in subs:
                sub.status = SubscriptionStatus.expired
                school = await s.get(School, sub.school_id)
                if school is not None:
                    school.status = SchoolStatus.suspended
                expired += 1
    finally:
        await engine.dispose()
    return expired
