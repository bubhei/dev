"""Audit log endpoints (read-only; append-only at the DB level)."""

import uuid

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, SchoolId, require_permission, require_super_admin
from app.schemas.audit import AuditLogOut, AuditLogPlatformOut
from app.schemas.common import Page
from app.services import audit as audit_service

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get(
    "/platform",
    response_model=Page[AuditLogPlatformOut],
    dependencies=[Depends(require_super_admin)],
)
async def list_platform_audit_logs(
    db: DbSession,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    action: str | None = None,
    entity_type: str | None = None,
    q: str | None = None,
    school_id: uuid.UUID | None = None,
) -> Page[AuditLogPlatformOut]:
    """Cross-school audit trail for the super admin: who did what, where, when."""
    rows, total = await audit_service.list_platform_logs(
        db,
        limit=limit,
        offset=offset,
        action=action,
        entity_type=entity_type,
        q=q,
        school_id=school_id,
    )
    return Page(
        items=[AuditLogPlatformOut.from_row(log, school) for log, school in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "",
    response_model=Page[AuditLogOut],
    dependencies=[Depends(require_permission("audit:read"))],
)
async def list_audit_logs(
    db: DbSession,
    school_id: SchoolId,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    action: str | None = None,
    entity_type: str | None = None,
) -> Page[AuditLogOut]:
    items, total = await audit_service.list_logs(
        db, limit=limit, offset=offset, action=action, entity_type=entity_type
    )
    return Page(
        items=[AuditLogOut.model_validate(a) for a in items],
        total=total,
        limit=limit,
        offset=offset,
    )
