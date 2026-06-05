"""Student model (tenant-scoped).

Data minimization (PRD §15.4): only attendance-relevant fields. No religion,
medical, or extraneous demographics. ``photo_url`` points to encrypted object
storage; raw biometric data is never stored here.
"""

import enum
import uuid

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPKMixin


class Gender(enum.StrEnum):
    male = "male"
    female = "female"
    other = "other"


class StudentStatus(enum.StrEnum):
    active = "active"
    inactive = "inactive"
    transferred = "transferred"
    graduated = "graduated"


class Student(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    __tablename__ = "students"
    __table_args__ = (
        # Admission number is unique within a school (ignoring soft-deleted rows).
        Index(
            "uq_students_school_admission",
            "school_id",
            "admission_number",
            unique=True,
            postgresql_where="deleted_at IS NULL",
        ),
        Index("ix_students_full_name", "full_name"),
    )

    admission_number: Mapped[str] = mapped_column(String(50), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    gender: Mapped[Gender | None] = mapped_column(SAEnum(Gender, name="gender"), nullable=True)
    nemis_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[StudentStatus] = mapped_column(
        SAEnum(StudentStatus, name="student_status"),
        default=StudentStatus.active,
        nullable=False,
    )
    photo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)

    class_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("classes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    stream_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("streams.id", ondelete="SET NULL"), nullable=True, index=True
    )
