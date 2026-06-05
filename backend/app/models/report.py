"""Report run model (tenant-scoped) — PRD §3.9.

A report *run* captures the request (type, format, params), its status, and the
generated file. Generation is synchronous for now (status goes pending→ready in
the request); it is shaped to move into a Celery worker. The file is stored
inline here for the foundation; production should put it in object storage and
keep only a reference (PRD §4 object storage).
"""

import enum
import uuid

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Integer, LargeBinary, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TenantMixin, TimestampMixin, UUIDPKMixin


class ReportType(enum.StrEnum):
    daily_attendance = "daily_attendance"
    absence = "absence"
    late = "late"
    school_summary = "school_summary"
    device_activity = "device_activity"


class ReportFormat(enum.StrEnum):
    csv = "csv"
    xlsx = "xlsx"
    json = "json"


class ReportStatus(enum.StrEnum):
    pending = "pending"
    ready = "ready"
    failed = "failed"


class Report(UUIDPKMixin, TimestampMixin, TenantMixin, Base):
    __tablename__ = "reports"

    report_type: Mapped[ReportType] = mapped_column(
        SAEnum(ReportType, name="report_type"), nullable=False
    )
    fmt: Mapped[ReportFormat] = mapped_column(
        SAEnum(ReportFormat, name="report_format"), nullable=False
    )
    params: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    status: Mapped[ReportStatus] = mapped_column(
        SAEnum(ReportStatus, name="report_status"), default=ReportStatus.pending, nullable=False
    )

    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    content: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
