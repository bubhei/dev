"""Billing schemas: plans, subscriptions, payments, M-Pesa callback."""

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.payment import PaymentStatus
from app.models.subscription import SubscriptionStatus


class PlanCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=120)
    price_kes: int = Field(ge=0)
    billing_period: str = "yearly"
    student_limit: int = Field(default=0, ge=0)
    device_limit: int = Field(default=0, ge=0)
    sms_quota: int = Field(default=0, ge=0)
    features: dict[str, Any] = Field(default_factory=dict)


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    price_kes: int
    billing_period: str
    student_limit: int
    device_limit: int
    sms_quota: int
    features: dict[str, Any]
    is_active: bool


class SubscribeRequest(BaseModel):
    plan_id: uuid.UUID
    phone: str


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    plan_id: uuid.UUID
    status: SubscriptionStatus
    start_date: date | None
    end_date: date | None


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subscription_id: uuid.UUID | None
    amount_kes: int
    phone: str
    method: str
    status: PaymentStatus
    provider_ref: str | None
    mpesa_receipt: str | None
    failure_reason: str | None
    created_at: datetime


class SubscribeResponse(BaseModel):
    subscription: SubscriptionOut
    payment: PaymentOut


class MpesaCallback(BaseModel):
    checkout_request_id: str
    result_code: int  # 0 = success (Daraja convention)
    mpesa_receipt: str | None = None
    reason: str | None = None
