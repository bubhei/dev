"""Raw device scan events (tenant-scoped) — the gateway ingestion buffer.

Devices buffer scans while offline and replay them; the gateway accepts batches
**idempotently** via a per-device ``idempotency_key`` (unique with device_id),
so retried/duplicated uploads never create duplicate rows. This is also the
mechanism for duplicate-scan prevention (PRD §3.6).

The attendance engine (next slice) consumes unprocessed rows and resolves them
to students/sessions. No raw biometric data is ever stored here — only the
identifier the device matched locally.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TenantMixin, TimestampMixin, UUIDPKMixin


class ScanDirection(enum.StrEnum):
    in_ = "in"
    out = "out"


# Shared column type for the scan_direction PG enum. Reused by AttendanceSession
# so there is a single value-bound type object for the one DB enum. Stores enum
# *values* ("in"/"out") since the member name "in_" differs from its value.
SCAN_DIRECTION_ENUM = SAEnum(
    ScanDirection, name="scan_direction", values_callable=lambda e: [m.value for m in e]
)


class DeviceEvent(UUIDPKMixin, TimestampMixin, TenantMixin, Base):
    __tablename__ = "device_events"
    __table_args__ = (
        UniqueConstraint("device_id", "idempotency_key", name="uq_device_event_idempotency"),
    )

    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Client-generated, stable per logical scan; drives dedupe of replays.
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    # The identifier the device matched locally (e.g. admission no / device user id).
    external_user_id: Mapped[str] = mapped_column(String(80), nullable=False)
    direction: Mapped[ScanDirection | None] = mapped_column(SCAN_DIRECTION_ENUM, nullable=True)
    device_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Consumed by the attendance engine.
    processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
