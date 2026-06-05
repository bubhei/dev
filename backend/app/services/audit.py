"""Audit service: record an audited action.

Reads actor/ip/user-agent from the audit context and the school from the tenant
context, so call sites only state *what* happened. Inserts are part of the
caller's transaction (audit is mandatory, PRD §15 — it commits iff the action
does). The table is append-only at the DB level.
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_context import get_audit_context
from app.core.tenant import get_tenant
from app.models.audit import AuditLog


async def record(
    db: AsyncSession,
    action: str,
    *,
    entity_type: str | None = None,
    entity_id: Any = None,
    details: dict | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_label: str | None = None,
) -> None:
    actx = get_audit_context()
    db.add(
        AuditLog(
            school_id=get_tenant().school_id,
            actor_user_id=actor_user_id if actor_user_id is not None else actx.actor_user_id,
            actor_label=actor_label if actor_label is not None else actx.actor_label,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            ip_address=actx.ip_address,
            user_agent=(actx.user_agent or "")[:255] or None,
            details=details or {},
        )
    )
    await db.flush()


async def list_logs(
    db: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    action: str | None = None,
    entity_type: str | None = None,
) -> tuple[list[AuditLog], int]:
    from sqlalchemy import func

    filters = []
    if action is not None:
        filters.append(AuditLog.action == action)
    if entity_type is not None:
        filters.append(AuditLog.entity_type == entity_type)

    total = await db.scalar(select(func.count()).select_from(AuditLog).where(*filters))
    rows = await db.scalars(
        select(AuditLog)
        .where(*filters)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(rows), int(total or 0)


async def list_platform_logs(
    db: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    action: str | None = None,
    entity_type: str | None = None,
    q: str | None = None,
    school_id: uuid.UUID | None = None,
) -> tuple[list[tuple[AuditLog, Any]], int]:
    """Cross-school audit trail for the super admin (relies on RLS bypass).
    Returns (audit_log, school) rows so the school can be shown."""
    from sqlalchemy import func, or_

    from app.models.school import School

    filters = []
    if action is not None:
        filters.append(AuditLog.action == action)
    if entity_type is not None:
        filters.append(AuditLog.entity_type == entity_type)
    if school_id is not None:
        filters.append(AuditLog.school_id == school_id)
    if q and len(q.strip()) >= 2:
        pattern = f"%{q.lower().strip()}%"
        filters.append(
            or_(
                func.lower(AuditLog.actor_label).like(pattern),
                func.lower(AuditLog.action).like(pattern),
            )
        )

    total = await db.scalar(select(func.count()).select_from(AuditLog).where(*filters))
    rows = (
        await db.execute(
            select(AuditLog, School)
            .outerjoin(School, AuditLog.school_id == School.id)
            .where(*filters)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return [(r[0], r[1]) for r in rows], int(total or 0)
