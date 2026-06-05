"""Notification schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.notification import (
    NotificationChannel,
    NotificationStatus,
    NotificationTrigger,
)


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID | None
    guardian_id: uuid.UUID | None
    channel: NotificationChannel
    trigger: NotificationTrigger
    recipient: str
    message: str
    status: NotificationStatus
    attempts: int
    provider_message_id: str | None
    created_at: datetime


class DispatchResult(BaseModel):
    sent: int
    failed: int
    sms_batches: int


class DeliveryReceipt(BaseModel):
    provider_message_id: str
    status: str  # provider-specific; "delivered"/"success" => delivered, else failed
