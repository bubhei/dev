"""Biometric consent schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.consent import ConsentStatus


class ConsentUpdate(BaseModel):
    status: ConsentStatus
    granted_by: str = Field(default="", max_length=255)


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    status: ConsentStatus
    granted_by: str
    status_changed_at: datetime | None
