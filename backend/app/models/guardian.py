"""Guardian model and the student<->guardian link (tenant-scoped).

A student may have multiple guardians; a guardian may have multiple students
(many-to-many). The link carries notification priority and the configurable
primary guardian (PRD §3.4).
"""

import enum
import uuid
from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPKMixin


class NotifyMethod(enum.StrEnum):
    sms = "sms"
    email = "email"
    both = "both"


class Guardian(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    __tablename__ = "guardians"
    __table_args__ = (
        # Dedupe guardians by phone within a school.
        Index(
            "uq_guardians_school_phone",
            "school_id",
            "phone",
            unique=True,
            postgresql_where="deleted_at IS NULL",
        ),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    relationship: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    preferred_method: Mapped[NotifyMethod] = mapped_column(
        SAEnum(NotifyMethod, name="notify_method"), default=NotifyMethod.sms, nullable=False
    )


class StudentGuardian(UUIDPKMixin, TimestampMixin, TenantMixin, Base):
    __tablename__ = "student_guardians"
    __table_args__ = (UniqueConstraint("student_id", "guardian_id", name="uq_student_guardian"),)

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    guardian_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("guardians.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Lower number = notified first.
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    # The primary guardian is always notified for free. Each *additional* guardian
    # only receives notifications once enabled (PRD §3.8 premium option):
    #   - notify_enabled  : admin comp / manual override (no expiry)
    #   - notify_until    : paid coverage end date (renewed by paying again)
    notify_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notify_until: Mapped[date | None] = mapped_column(Date, nullable=True)

    def notify_active(self, today: date) -> bool:
        """Whether this additional guardian should currently receive alerts."""
        return self.notify_enabled or (self.notify_until is not None and self.notify_until >= today)
