"""School (tenant) model — a global table; the root of tenant isolation."""

import enum

from sqlalchemy import Enum as SAEnum
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TimestampMixin, UUIDPKMixin


class SchoolStatus(enum.StrEnum):
    active = "active"
    inactive = "inactive"
    suspended = "suspended"  # e.g. subscription lapsed


class School(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "schools"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Subdomain label used for tenant resolution, e.g. "school1" -> school1.platform.com
    subdomain: Mapped[str] = mapped_column(String(63), nullable=False, unique=True, index=True)
    status: Mapped[SchoolStatus] = mapped_column(
        SAEnum(SchoolStatus, name="school_status"), default=SchoolStatus.active, nullable=False
    )
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Nairobi", nullable=False)
