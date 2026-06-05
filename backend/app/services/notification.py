"""Notification service: enqueue from attendance, batch dispatch, DLR handling.

Enqueue picks the student's primary guardian (then by priority) and creates a
pending Notification per channel implied by their preferred method. A separate
dispatch step sends them (SMS grouped into an SmsBatch) — in production a Celery
beat job every 5 minutes (PRD §3.8); here it's an admin-triggered endpoint.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.guardian import Guardian, NotifyMethod, StudentGuardian
from app.models.notification import (
    Notification,
    NotificationChannel,
    NotificationStatus,
    NotificationTrigger,
    SmsBatch,
)
from app.models.student import Student
from app.schemas.notification import DispatchResult
from app.services import providers


def _message(trigger: NotificationTrigger, student: Student, when: str) -> str:
    name = student.full_name
    match trigger:
        case NotificationTrigger.arrival:
            return f"{name} arrived at school at {when}."
        case NotificationTrigger.late_arrival:
            return f"{name} arrived LATE at school at {when}."
        case NotificationTrigger.departure:
            return f"{name} left school at {when}."
        case NotificationTrigger.absence:
            return f"{name} was marked ABSENT today ({when})."
    return f"Attendance update for {name}."


def _channels(method: NotifyMethod) -> list[NotificationChannel]:
    if method == NotifyMethod.email:
        return [NotificationChannel.email]
    if method == NotifyMethod.both:
        return [NotificationChannel.sms, NotificationChannel.email]
    return [NotificationChannel.sms]


async def enqueue_for_attendance(
    db: AsyncSession,
    *,
    school_id: uuid.UUID,
    student: Student,
    trigger: NotificationTrigger,
    when: str,
) -> int:
    """Create pending notifications for the student's eligible guardians.

    Billing rule (PRD §3.8): the first/primary guardian is notified for free;
    each *additional* guardian is only notified once it has been enabled
    (``StudentGuardian.notify_enabled``, paid for). Returns the number of
    notifications created (0 if no reachable, eligible guardian).
    """
    rows = (
        await db.execute(
            select(Guardian, StudentGuardian)
            .join(StudentGuardian, StudentGuardian.guardian_id == Guardian.id)
            .where(StudentGuardian.student_id == student.id, Guardian.deleted_at.is_(None))
            .order_by(StudentGuardian.is_primary.desc(), StudentGuardian.priority)
        )
    ).all()
    if not rows:
        return 0

    # The first guardian (primary, else lowest priority) is free; the rest must
    # have active (paid, unexpired — or comped) coverage to receive notifications.
    today = datetime.now(UTC).date()
    eligible = [
        guardian
        for i, (guardian, link) in enumerate(rows)
        if i == 0 or link.notify_active(today)
    ]

    message = _message(trigger, student, when)
    created = 0
    for guardian in eligible:
        for channel in _channels(guardian.preferred_method):
            recipient = guardian.phone if channel == NotificationChannel.sms else guardian.email
            if not recipient:
                continue
            db.add(
                Notification(
                    school_id=school_id,
                    student_id=student.id,
                    guardian_id=guardian.id,
                    channel=channel,
                    trigger=trigger,
                    recipient=recipient,
                    message=message,
                )
            )
            created += 1
    if created:
        await db.flush()
    return created


async def dispatch_pending(db: AsyncSession, *, school_id: uuid.UUID) -> DispatchResult:
    pending = list(
        await db.scalars(
            select(Notification)
            .where(Notification.status == NotificationStatus.pending)
            .order_by(Notification.created_at)
        )
    )
    if not pending:
        return DispatchResult(sent=0, failed=0, sms_batches=0)

    sms_items = [n for n in pending if n.channel == NotificationChannel.sms]
    batch: SmsBatch | None = None
    if sms_items:
        batch = SmsBatch(school_id=school_id, provider=settings.NOTIFICATIONS_PROVIDER)
        db.add(batch)
        await db.flush()

    now = datetime.now(UTC)
    sent = failed = 0
    for n in pending:
        n.attempts += 1
        if n.channel == NotificationChannel.sms:
            n.sms_batch_id = batch.id if batch else None
            result = await providers.send_sms(n.recipient, n.message)
        else:
            result = await providers.send_email(n.recipient, "School attendance", n.message)

        if result.ok:
            n.status = NotificationStatus.sent
            n.provider_message_id = result.provider_message_id
            n.sent_at = now
            sent += 1
        else:
            n.status = NotificationStatus.failed
            n.error = (result.error or "")[:255]
            failed += 1

    if batch is not None:
        batch.count = len(sms_items)
        batch.sent_at = now
    await db.flush()
    return DispatchResult(sent=sent, failed=failed, sms_batches=1 if batch else 0)


async def handle_delivery_receipt(
    db: AsyncSession, *, provider_message_id: str, delivered: bool
) -> bool:
    """Apply a provider delivery receipt. Cross-tenant by nature (no subdomain);
    the caller elevates RLS before invoking. Returns True if a row matched."""
    n = await db.scalar(
        select(Notification).where(Notification.provider_message_id == provider_message_id)
    )
    if n is None:
        return False
    if delivered:
        n.status = NotificationStatus.delivered
        n.delivered_at = datetime.now(UTC)
    else:
        n.status = NotificationStatus.failed
        n.error = "delivery failed (provider receipt)"
    await db.flush()
    return True


async def list_notifications(
    db: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    status: NotificationStatus | None = None,
    student_id: uuid.UUID | None = None,
    channel: NotificationChannel | None = None,
) -> tuple[list[Notification], int]:
    filters = []
    if status is not None:
        filters.append(Notification.status == status)
    if student_id is not None:
        filters.append(Notification.student_id == student_id)
    if channel is not None:
        filters.append(Notification.channel == channel)

    total = await db.scalar(select(func.count()).select_from(Notification).where(*filters))
    rows = await db.scalars(
        select(Notification)
        .where(*filters)
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(rows), int(total or 0)
