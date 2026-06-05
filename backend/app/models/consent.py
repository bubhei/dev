"""Biometric consent record (tenant-scoped), per Kenya DPA (PRD §15.3).

One record per student. Enrollment of fingerprints MUST be gated on
``status == granted`` (enforced in the enrollment slice). Status transitions
are timestamped for auditability.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TenantMixin, TimestampMixin, UUIDPKMixin


class ConsentStatus(enum.StrEnum):
    pending = "pending"
    granted = "granted"
    revoked = "revoked"


class Consent(UUIDPKMixin, TimestampMixin, TenantMixin, Base):
    __tablename__ = "consents"
    __table_args__ = (UniqueConstraint("student_id", name="uq_consents_student"),)

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[ConsentStatus] = mapped_column(
        SAEnum(ConsentStatus, name="consent_status"),
        default=ConsentStatus.pending,
        nullable=False,
    )
    # Who consented / notes (e.g. "Parent: Jane Doe"); kept minimal.
    granted_by: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    status_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
