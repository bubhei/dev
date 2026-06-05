"""Notification endpoints: list and batch dispatch."""

import uuid

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, SchoolId, require_permission
from app.models.notification import NotificationChannel, NotificationStatus
from app.schemas.common import Page
from app.schemas.notification import DispatchResult, NotificationOut
from app.services import notification as notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get(
    "",
    response_model=Page[NotificationOut],
    dependencies=[Depends(require_permission("notifications:read"))],
)
async def list_notifications(
    db: DbSession,
    school_id: SchoolId,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status_filter: NotificationStatus | None = Query(None, alias="status"),
    student_id: uuid.UUID | None = None,
    channel: NotificationChannel | None = None,
) -> Page[NotificationOut]:
    items, total = await notification_service.list_notifications(
        db, limit=limit, offset=offset, status=status_filter, student_id=student_id, channel=channel
    )
    return Page(
        items=[NotificationOut.model_validate(n) for n in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/dispatch",
    response_model=DispatchResult,
    dependencies=[Depends(require_permission("notifications:manage"))],
)
async def dispatch(db: DbSession, school_id: SchoolId) -> DispatchResult:
    """Send pending notifications (SMS grouped into a batch).

    Synchronous for now; in production this is a Celery beat job every 5 minutes.
    """
    return await notification_service.dispatch_pending(db, school_id=school_id)
