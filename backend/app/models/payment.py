"""Payment model (tenant-scoped) — M-Pesa STK-push lifecycle — PRD §3.11.

A payment is created ``pending`` when an STK push is initiated; the M-Pesa
callback later marks it ``completed`` (with the receipt) or ``failed``. On
completion the linked subscription is activated.
"""

import enum
import uuid

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TenantMixin, TimestampMixin, UUIDPKMixin


class PaymentMethod(enum.StrEnum):
    mpesa = "mpesa"


class PaymentStatus(enum.StrEnum):
    pending = "pending"
    completed = "completed"
    failed = "failed"


class Payment(UUIDPKMixin, TimestampMixin, TenantMixin, Base):
    __tablename__ = "payments"

    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True
    )
    # Set instead of subscription_id when a parent pays to enable notifications
    # for a specific student<->guardian link (premium extra-guardian alerts).
    student_guardian_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("student_guardians.id", ondelete="SET NULL"), nullable=True
    )
    amount_kes: Mapped[int] = mapped_column(Integer, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    method: Mapped[PaymentMethod] = mapped_column(
        SAEnum(PaymentMethod, name="payment_method"), default=PaymentMethod.mpesa, nullable=False
    )
    status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus, name="payment_status"), default=PaymentStatus.pending, nullable=False
    )
    # M-Pesa STK-push CheckoutRequestID; how the callback finds this payment.
    provider_ref: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    mpesa_receipt: Mapped[str | None] = mapped_column(String(40), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
