"""Guardian and student-guardian link schemas."""

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.phone import InvalidPhoneError, normalize_msisdn
from app.models.guardian import NotifyMethod


class GuardianCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    phone: str
    email: EmailStr | None = None
    relationship: str = Field(default="", max_length=50)
    preferred_method: NotifyMethod = NotifyMethod.sms

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, v: str) -> str:
        try:
            return normalize_msisdn(v)
        except InvalidPhoneError as exc:
            raise ValueError(str(exc)) from exc


class GuardianOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    phone: str
    email: EmailStr | None
    relationship: str
    preferred_method: NotifyMethod


class StudentGuardianLink(BaseModel):
    guardian_id: uuid.UUID
    is_primary: bool = False
    priority: int = Field(default=100, ge=0)


class StudentGuardianUpdate(BaseModel):
    """Patch an existing student<->guardian link (primary flag / priority / notify)."""

    is_primary: bool | None = None
    priority: int | None = Field(default=None, ge=0)
    notify_enabled: bool | None = None
    # Send explicit null to clear paid coverage (e.g. on disable); omit to leave as-is.
    notify_until: date | None = None


class StudentGuardianOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    guardian_id: uuid.UUID
    is_primary: bool
    priority: int
    notify_enabled: bool
    notify_until: date | None


class GuardianNotifyPaymentOut(BaseModel):
    """Result of starting a parent payment to enable an extra guardian's alerts."""

    payment_id: uuid.UUID
    status: str
    amount_kes: int
    phone: str
    checkout_request_id: str | None
    failure_reason: str | None
