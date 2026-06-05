"""Report schemas."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.report import ReportFormat, ReportStatus, ReportType


class ReportCreate(BaseModel):
    report_type: ReportType
    fmt: ReportFormat = ReportFormat.csv
    # e.g. {"date": "2026-06-01", "session_id": "<uuid>"}
    params: dict[str, Any] = Field(default_factory=dict)


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_type: ReportType
    fmt: ReportFormat
    status: ReportStatus
    params: dict[str, Any]
    filename: str | None
    row_count: int
    error: str | None
    created_at: datetime
