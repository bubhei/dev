"""Device model (tenant-scoped) — ZKTeco-class fingerprint readers.

Device authentication is realistic for the hardware (PRD §3.6): a per-device
API key, not JWT/mTLS. The key is ``{api_key_id}.{secret}``; we store the
``api_key_id`` (indexed, for lookup) and an Argon2 hash of the secret. Online
status is derived from heartbeats. Serial numbers are globally unique so a
physical device can't be registered to two schools.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPKMixin


class DeviceStatus(enum.StrEnum):
    active = "active"
    revoked = "revoked"


class Device(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    __tablename__ = "devices"
    __table_args__ = (
        Index(
            "uq_devices_serial",
            "serial_number",
            unique=True,
            postgresql_where="deleted_at IS NULL",
        ),
        Index("uq_devices_api_key_id", "api_key_id", unique=True),
    )

    serial_number: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    firmware_version: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)

    location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[DeviceStatus] = mapped_column(
        SAEnum(DeviceStatus, name="device_status"), default=DeviceStatus.active, nullable=False
    )

    # Device auth.
    api_key_id: Mapped[str] = mapped_column(String(64), nullable=False)
    api_key_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # Connectivity (set by heartbeats).
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    online: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
