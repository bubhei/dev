"""Subscription plan model — platform-defined, global (no tenant) — PRD §3.11.

A plan defines limits (students, devices, SMS quota), premium feature flags, and
the yearly price in whole KES. Schools subscribe to a plan.
"""

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TimestampMixin, UUIDPKMixin


class Plan(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "plans"

    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    price_kes: Mapped[int] = mapped_column(Integer, nullable=False)  # whole KES, yearly
    billing_period: Mapped[str] = mapped_column(String(20), default="yearly", nullable=False)
    student_limit: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # 0 = unlimited
    device_limit: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sms_quota: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    features: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
