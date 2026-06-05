"""Attendance sessions and resolved attendance logs (tenant-scoped).

A *session* is a recurring daily window (e.g. "Morning reporting", 07:00–08:00,
late after 07:30, Mon–Fri). Device scans falling in a session's window resolve
to an *attendance log*: one row per (student, session, date) with a status.
Absence is the *absence* of a log after the window closes — filled in by the
sweep job (PRD §3.7).
"""

import enum
import uuid
from datetime import date, datetime, time

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Time, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPKMixin
from app.models.device_event import SCAN_DIRECTION_ENUM, ScanDirection


class SessionType(enum.StrEnum):
    reporting = "reporting"
    departure = "departure"
    custom = "custom"


class AttendanceStatus(enum.StrEnum):
    present = "present"
    late = "late"
    absent = "absent"
    excused = "excused"


class AttendanceSource(enum.StrEnum):
    device = "device"
    manual = "manual"
    system = "system"


class AttendanceSession(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    __tablename__ = "attendance_sessions"
    __table_args__ = (
        UniqueConstraint("school_id", "name", name="uq_attendance_sessions_school_name"),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    session_type: Mapped[SessionType] = mapped_column(
        SAEnum(SessionType, name="session_type"), nullable=False
    )
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    # Reporting sessions: scans after this (but within the window) are "late".
    late_after: Mapped[time | None] = mapped_column(Time, nullable=True)
    # Which scan direction counts for this session (None = any). Shares the one
    # value-bound scan_direction type with DeviceEvent (create_type handled by
    # the migration, so no duplicate-CREATE at runtime).
    direction: Mapped[ScanDirection | None] = mapped_column(
        SCAN_DIRECTION_ENUM.copy(), nullable=True
    )
    # ISO weekdays the session runs (0=Mon … 6=Sun).
    active_weekdays: Mapped[list[int]] = mapped_column(ARRAY(Integer), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)


class AttendanceLog(UUIDPKMixin, TimestampMixin, TenantMixin, Base):
    __tablename__ = "attendance_logs"
    __table_args__ = (
        UniqueConstraint("student_id", "session_id", "date", name="uq_attendance_log_unique"),
        Index("ix_attendance_logs_date", "date"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[AttendanceStatus] = mapped_column(
        SAEnum(AttendanceStatus, name="attendance_status"), nullable=False
    )
    check_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[AttendanceSource] = mapped_column(
        SAEnum(AttendanceSource, name="attendance_source"),
        default=AttendanceSource.device,
        nullable=False,
    )
    device_event_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("device_events.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str] = mapped_column(String(255), default="", nullable=False)
