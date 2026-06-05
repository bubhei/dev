"""Notification and SMS-batch models (tenant-scoped) — PRD §3.8.

Attendance triggers create one ``Notification`` per recipient/channel in
``pending``. A batch dispatcher sends them (SMS grouped into an ``SmsBatch``)
and records provider message ids; a delivery-receipt webhook later flips status
to ``delivered``/``failed``. Recipient contact is snapshotted so the record is
accurate even if the guardian later changes details.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TenantMixin, TimestampMixin, UUIDPKMixin


class NotificationChannel(enum.StrEnum):
    sms = "sms"
    email = "email"


class NotificationTrigger(enum.StrEnum):
    arrival = "arrival"
    departure = "departure"
    late_arrival = "late_arrival"
    absence = "absence"


class NotificationStatus(enum.StrEnum):
    pending = "pending"
    sent = "sent"
    delivered = "delivered"
    failed = "failed"


class SmsBatch(UUIDPKMixin, TimestampMixin, TenantMixin, Base):
    __tablename__ = "sms_batches"

    count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    provider: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Notification(UUIDPKMixin, TimestampMixin, TenantMixin, Base):
    __tablename__ = "notifications"

    student_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("students.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    guardian_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("guardians.id", ondelete="SET NULL"), nullable=True
    )
    channel: Mapped[NotificationChannel] = mapped_column(
        SAEnum(NotificationChannel, name="notification_channel"), nullable=False
    )
    trigger: Mapped[NotificationTrigger] = mapped_column(
        SAEnum(NotificationTrigger, name="notification_trigger"), nullable=False
    )
    recipient: Mapped[str] = mapped_column(String(320), nullable=False)  # phone or email snapshot
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[NotificationStatus] = mapped_column(
        SAEnum(NotificationStatus, name="notification_status"),
        default=NotificationStatus.pending,
        nullable=False,
        index=True,
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    sms_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sms_batches.id", ondelete="SET NULL"), nullable=True
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
