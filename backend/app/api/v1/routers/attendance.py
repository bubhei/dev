"""Attendance engine endpoints: sessions, calendar, processing, sweep,
manual override, logs, and summary."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, SchoolId, require_permission
from app.models.attendance import AttendanceStatus
from app.models.user import User
from app.schemas.attendance import (
    AttendanceLogOut,
    AttendanceSummary,
    HolidayCreate,
    HolidayOut,
    ManualAttendance,
    ProcessResult,
    SessionCreate,
    SessionOut,
    SweepRequest,
    SweepResult,
)
from app.schemas.common import Page
from app.services import attendance as attendance_service
from app.services import calendar as calendar_service

router = APIRouter(prefix="/attendance", tags=["attendance"])


# ------------------------------------------------------ sessions
@router.post(
    "/sessions",
    response_model=SessionOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("attendance:edit"))],
)
async def create_session(body: SessionCreate, db: DbSession, school_id: SchoolId) -> SessionOut:
    session = await attendance_service.create_session(db, body, school_id=school_id)
    return SessionOut.model_validate(session)


@router.get(
    "/sessions",
    response_model=list[SessionOut],
    dependencies=[Depends(require_permission("attendance:read"))],
)
async def list_sessions(db: DbSession, school_id: SchoolId) -> list[SessionOut]:
    return [SessionOut.model_validate(s) for s in await attendance_service.list_sessions(db)]


# ------------------------------------------------------ calendar
@router.post(
    "/holidays",
    response_model=HolidayOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("attendance:edit"))],
)
async def create_holiday(body: HolidayCreate, db: DbSession, school_id: SchoolId) -> HolidayOut:
    holiday = await calendar_service.create_holiday(db, body, school_id=school_id)
    return HolidayOut.model_validate(holiday)


@router.get(
    "/holidays",
    response_model=list[HolidayOut],
    dependencies=[Depends(require_permission("attendance:read"))],
)
async def list_holidays(db: DbSession, school_id: SchoolId) -> list[HolidayOut]:
    return [HolidayOut.model_validate(h) for h in await calendar_service.list_holidays(db)]


# ------------------------------------------------------ engine ops
@router.post(
    "/process",
    response_model=ProcessResult,
    dependencies=[Depends(require_permission("attendance:edit"))],
)
async def process_events(db: DbSession, school_id: SchoolId) -> ProcessResult:
    """Resolve buffered device events into attendance logs.

    Synchronous for now; in production this runs as a Celery worker/beat job.
    """
    return await attendance_service.process_pending_events(db, school_id=school_id)


@router.post(
    "/sweep",
    response_model=SweepResult,
    dependencies=[Depends(require_permission("attendance:edit"))],
)
async def sweep(body: SweepRequest, db: DbSession, school_id: SchoolId) -> SweepResult:
    """Mark not-yet-recorded active students Absent for a session/date."""
    return await attendance_service.sweep_session(
        db, school_id=school_id, session_id=body.session_id, day=body.date
    )


@router.post("/manual", response_model=AttendanceLogOut)
async def manual_override(
    body: ManualAttendance,
    db: DbSession,
    school_id: SchoolId,
    user: Annotated[User, Depends(require_permission("attendance:edit"))],
) -> AttendanceLogOut:
    log = await attendance_service.manual_set(db, body, school_id=school_id, user_id=user.id)
    return AttendanceLogOut.model_validate(log)


# ------------------------------------------------------ queries
@router.get(
    "/logs",
    response_model=Page[AttendanceLogOut],
    dependencies=[Depends(require_permission("attendance:read"))],
)
async def list_logs(
    db: DbSession,
    school_id: SchoolId,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    day: date | None = Query(None, alias="date"),
    session_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    status_filter: AttendanceStatus | None = Query(None, alias="status"),
) -> Page[AttendanceLogOut]:
    items, total = await attendance_service.list_logs(
        db,
        limit=limit,
        offset=offset,
        day=day,
        session_id=session_id,
        student_id=student_id,
        status=status_filter,
    )
    return Page(
        items=[AttendanceLogOut.model_validate(log) for log in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/summary",
    response_model=AttendanceSummary,
    dependencies=[Depends(require_permission("attendance:read"))],
)
async def attendance_summary(
    db: DbSession,
    school_id: SchoolId,
    session_id: uuid.UUID,
    day: Annotated[date, Query(alias="date")],
) -> AttendanceSummary:
    return await attendance_service.summary(db, session_id=session_id, day=day)
