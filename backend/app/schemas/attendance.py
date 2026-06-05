"""Attendance and calendar schemas."""

import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.attendance import AttendanceStatus, SessionType
from app.models.device_event import ScanDirection


# ----------------------------------------------------- calendar
class HolidayCreate(BaseModel):
    date: date
    name: str = Field(default="", max_length=120)


class HolidayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date: date
    name: str


# ----------------------------------------------------- sessions
class SessionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    session_type: SessionType
    start_time: time
    end_time: time
    late_after: time | None = None
    direction: ScanDirection | None = None
    active_weekdays: list[int] = Field(default=[0, 1, 2, 3, 4])

    @model_validator(mode="after")
    def _check(self) -> "SessionCreate":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        if self.late_after and not (self.start_time <= self.late_after <= self.end_time):
            raise ValueError("late_after must fall within the session window")
        if any(d < 0 or d > 6 for d in self.active_weekdays):
            raise ValueError("active_weekdays must be 0-6 (Mon-Sun)")
        return self


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    session_type: SessionType
    start_time: time
    end_time: time
    late_after: time | None
    direction: ScanDirection | None
    active_weekdays: list[int]
    is_active: bool


# ----------------------------------------------------- logs
class AttendanceLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    session_id: uuid.UUID
    date: date
    status: AttendanceStatus
    check_time: datetime | None
    source: str
    note: str


class ManualAttendance(BaseModel):
    student_id: uuid.UUID
    session_id: uuid.UUID
    date: date
    status: AttendanceStatus
    note: str = Field(default="", max_length=255)


class SweepRequest(BaseModel):
    session_id: uuid.UUID
    date: date


class ProcessResult(BaseModel):
    processed: int  # events consumed
    logs_created: int
    unmatched: int  # events with no student / no session


class SweepResult(BaseModel):
    marked_absent: int
    skipped_reason: str | None = None  # set when the date is not a school day


class AttendanceSummary(BaseModel):
    session_id: uuid.UUID
    date: date
    present: int
    late: int
    absent: int
    excused: int
    total: int
