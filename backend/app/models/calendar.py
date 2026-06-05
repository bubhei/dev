"""School calendar (tenant-scoped). Non-school days for the absence engine.

Weekends are treated as non-school days by rule; this table captures additional
holidays/closures. Academic years and terms are a planned follow-up (PRD §3.7);
the absence sweep only needs "is this a school day?".
"""

from datetime import date

from sqlalchemy import Date, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPKMixin


class Holiday(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    __tablename__ = "holidays"
    __table_args__ = (UniqueConstraint("school_id", "date", name="uq_holidays_school_date"),)

    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
