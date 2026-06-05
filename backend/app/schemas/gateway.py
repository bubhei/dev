"""Device-facing gateway schemas (heartbeat, event ingestion)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.device_event import ScanDirection


class HeartbeatRequest(BaseModel):
    firmware_version: str | None = Field(default=None, max_length=50)


class HeartbeatResponse(BaseModel):
    status: str = "ok"
    server_time: datetime


class ScanEvent(BaseModel):
    # Stable per logical scan; the device reuses it when replaying buffered scans.
    idempotency_key: str = Field(min_length=1, max_length=80)
    external_user_id: str = Field(min_length=1, max_length=80)
    direction: ScanDirection | None = None
    device_timestamp: datetime


class EventBatch(BaseModel):
    events: list[ScanEvent] = Field(min_length=1, max_length=500)


class EventBatchResult(BaseModel):
    accepted: int  # newly stored
    duplicates: int  # already seen (idempotent no-op)
