"""Class and stream models (tenant-scoped).

A class (e.g. "Form 1") has streams (e.g. "A", "B"). Students reference a class
and optionally a stream.
"""

import uuid

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPKMixin


class SchoolClass(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    __tablename__ = "classes"
    __table_args__ = (UniqueConstraint("school_id", "name", name="uq_classes_school_name"),)

    name: Mapped[str] = mapped_column(String(100), nullable=False)


class Stream(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    __tablename__ = "streams"
    __table_args__ = (UniqueConstraint("class_id", "name", name="uq_streams_class_name"),)

    class_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
