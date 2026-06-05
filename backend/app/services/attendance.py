"""Attendance engine service.

Pipeline: device scans (``device_events``) are resolved to ``attendance_logs``
keyed on (student, session, date). Status is present/late from the session
window; absence is filled in by a sweep after the window closes; staff can
manually override. Times are interpreted in the school's timezone.
"""

import uuid
from datetime import date, time
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.attendance import (
    AttendanceLog,
    AttendanceSession,
    AttendanceSource,
    AttendanceStatus,
    SessionType,
)
from app.models.device_event import DeviceEvent, ScanDirection
from app.models.notification import NotificationTrigger
from app.models.school import School
from app.models.student import Student, StudentStatus
from app.schemas.attendance import (
    AttendanceSummary,
    ManualAttendance,
    ProcessResult,
    SessionCreate,
    SweepResult,
)
from app.services import audit as audit_service
from app.services import calendar as calendar_service
from app.services import notification as notification_service


def _trigger_for(session: AttendanceSession, status: AttendanceStatus) -> NotificationTrigger:
    if session.session_type == SessionType.departure:
        return NotificationTrigger.departure
    if status == AttendanceStatus.late:
        return NotificationTrigger.late_arrival
    return NotificationTrigger.arrival


# ----------------------------------------------------- sessions
async def create_session(
    db: AsyncSession, data: SessionCreate, *, school_id: uuid.UUID
) -> AttendanceSession:
    existing = await db.scalar(
        select(AttendanceSession).where(
            AttendanceSession.name == data.name, AttendanceSession.deleted_at.is_(None)
        )
    )
    if existing is not None:
        raise ConflictError(f"A session named '{data.name}' already exists")
    session = AttendanceSession(
        school_id=school_id,
        name=data.name,
        session_type=data.session_type,
        start_time=data.start_time,
        end_time=data.end_time,
        late_after=data.late_after,
        direction=data.direction,
        active_weekdays=sorted(set(data.active_weekdays)),
    )
    db.add(session)
    await db.flush()
    return session


async def list_sessions(db: AsyncSession) -> list[AttendanceSession]:
    rows = await db.scalars(
        select(AttendanceSession)
        .where(AttendanceSession.deleted_at.is_(None))
        .order_by(AttendanceSession.start_time)
    )
    return list(rows)


async def get_session(db: AsyncSession, session_id: uuid.UUID) -> AttendanceSession:
    session = await db.scalar(
        select(AttendanceSession).where(
            AttendanceSession.id == session_id, AttendanceSession.deleted_at.is_(None)
        )
    )
    if session is None:
        raise NotFoundError("Attendance session not found")
    return session


# ----------------------------------------------------- pure helpers
def _match_session(
    sessions: list[AttendanceSession],
    direction: ScanDirection | None,
    weekday: int,
    t: time,
) -> AttendanceSession | None:
    """Pick the session whose window contains the scan on this weekday.

    A session with a fixed direction only matches scans of that direction;
    a directionless session matches any scan.
    """
    candidates = [
        s
        for s in sessions
        if weekday in s.active_weekdays
        and s.start_time <= t <= s.end_time
        and (s.direction is None or direction is None or s.direction == direction)
    ]
    if not candidates:
        return None
    # Prefer an exact direction match, then the earliest window.
    candidates.sort(key=lambda s: (s.direction != direction, s.start_time))
    return candidates[0]


def _status_for(session: AttendanceSession, t: time) -> AttendanceStatus:
    if (
        session.session_type == SessionType.reporting
        and session.late_after
        and t > session.late_after
    ):
        return AttendanceStatus.late
    return AttendanceStatus.present


# ----------------------------------------------------- processing
async def process_pending_events(db: AsyncSession, *, school_id: uuid.UUID) -> ProcessResult:
    school = await db.get(School, school_id)
    tz = ZoneInfo(school.timezone) if school else ZoneInfo("UTC")

    sessions = await list_sessions(db)
    active_sessions = [s for s in sessions if s.is_active]

    events = list(
        await db.scalars(
            select(DeviceEvent)
            .where(DeviceEvent.processed.is_(False))
            .order_by(DeviceEvent.device_timestamp)
        )
    )

    processed = logs_created = unmatched = 0
    for ev in events:
        processed += 1
        ev.processed = True

        student = await db.scalar(
            select(Student).where(
                Student.admission_number == ev.external_user_id, Student.deleted_at.is_(None)
            )
        )
        if student is None:
            unmatched += 1
            continue

        local = ev.device_timestamp.astimezone(tz)
        session = _match_session(active_sessions, ev.direction, local.weekday(), local.time())
        if session is None:
            unmatched += 1
            continue

        # Duplicate-scan prevention: first valid scan for (student, session, day) wins.
        existing = await db.scalar(
            select(AttendanceLog).where(
                AttendanceLog.student_id == student.id,
                AttendanceLog.session_id == session.id,
                AttendanceLog.date == local.date(),
            )
        )
        if existing is not None:
            continue

        status = _status_for(session, local.time())
        db.add(
            AttendanceLog(
                school_id=school_id,
                student_id=student.id,
                session_id=session.id,
                date=local.date(),
                status=status,
                check_time=ev.device_timestamp,
                source=AttendanceSource.device,
                device_event_id=ev.id,
            )
        )
        logs_created += 1
        await notification_service.enqueue_for_attendance(
            db,
            school_id=school_id,
            student=student,
            trigger=_trigger_for(session, status),
            when=local.strftime("%H:%M"),
        )

    await db.flush()
    return ProcessResult(processed=processed, logs_created=logs_created, unmatched=unmatched)


# ----------------------------------------------------- absence sweep
async def sweep_session(
    db: AsyncSession, *, school_id: uuid.UUID, session_id: uuid.UUID, day: date
) -> SweepResult:
    session = await get_session(db, session_id)

    if not await calendar_service.is_school_day(db, day):
        return SweepResult(marked_absent=0, skipped_reason="not a school day")
    if day.weekday() not in session.active_weekdays:
        return SweepResult(marked_absent=0, skipped_reason="session does not run on this weekday")

    active = list(
        await db.scalars(
            select(Student).where(
                Student.status == StudentStatus.active, Student.deleted_at.is_(None)
            )
        )
    )
    logged_ids = set(
        (
            await db.scalars(
                select(AttendanceLog.student_id).where(
                    AttendanceLog.session_id == session_id, AttendanceLog.date == day
                )
            )
        ).all()
    )

    marked = 0
    for student in active:
        if student.id in logged_ids:
            continue
        db.add(
            AttendanceLog(
                school_id=school_id,
                student_id=student.id,
                session_id=session_id,
                date=day,
                status=AttendanceStatus.absent,
                source=AttendanceSource.system,
            )
        )
        await notification_service.enqueue_for_attendance(
            db,
            school_id=school_id,
            student=student,
            trigger=NotificationTrigger.absence,
            when=day.isoformat(),
        )
        marked += 1
    await db.flush()
    return SweepResult(marked_absent=marked)


# ----------------------------------------------------- manual override
async def manual_set(
    db: AsyncSession, data: ManualAttendance, *, school_id: uuid.UUID, user_id: uuid.UUID
) -> AttendanceLog:
    student = await db.scalar(
        select(Student).where(Student.id == data.student_id, Student.deleted_at.is_(None))
    )
    if student is None:
        raise ValidationError("student_id does not exist")
    await get_session(db, data.session_id)  # 404 if missing

    log = await db.scalar(
        select(AttendanceLog).where(
            AttendanceLog.student_id == data.student_id,
            AttendanceLog.session_id == data.session_id,
            AttendanceLog.date == data.date,
        )
    )
    if log is None:
        log = AttendanceLog(
            school_id=school_id,
            student_id=data.student_id,
            session_id=data.session_id,
            date=data.date,
            status=data.status,
        )
        db.add(log)
    log.status = data.status
    log.source = AttendanceSource.manual
    log.recorded_by = user_id
    log.note = data.note
    await db.flush()
    await audit_service.record(
        db,
        "attendance.edit",
        entity_type="attendance_log",
        entity_id=log.id,
        details={"status": data.status.value, "student_id": str(data.student_id)},
    )
    return log


# ----------------------------------------------------- queries
async def list_logs(
    db: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    day: date | None = None,
    session_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    status: AttendanceStatus | None = None,
) -> tuple[list[AttendanceLog], int]:
    filters = []
    if day is not None:
        filters.append(AttendanceLog.date == day)
    if session_id is not None:
        filters.append(AttendanceLog.session_id == session_id)
    if student_id is not None:
        filters.append(AttendanceLog.student_id == student_id)
    if status is not None:
        filters.append(AttendanceLog.status == status)

    total = await db.scalar(select(func.count()).select_from(AttendanceLog).where(*filters))
    rows = await db.scalars(
        select(AttendanceLog)
        .where(*filters)
        .order_by(AttendanceLog.date.desc(), AttendanceLog.check_time)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), int(total or 0)


async def summary(db: AsyncSession, *, session_id: uuid.UUID, day: date) -> AttendanceSummary:
    await get_session(db, session_id)
    rows = await db.execute(
        select(AttendanceLog.status, func.count())
        .where(AttendanceLog.session_id == session_id, AttendanceLog.date == day)
        .group_by(AttendanceLog.status)
    )
    counts = {status: 0 for status in AttendanceStatus}
    for status, n in rows:
        counts[status] = n
    return AttendanceSummary(
        session_id=session_id,
        date=day,
        present=counts[AttendanceStatus.present],
        late=counts[AttendanceStatus.late],
        absent=counts[AttendanceStatus.absent],
        excused=counts[AttendanceStatus.excused],
        total=sum(counts.values()),
    )
