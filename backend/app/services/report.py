"""Report generation service.

Builds a dataset (columns + rows) per report type from the attendance/device
data, serializes it to CSV/XLSX/JSON, and stores the file on the report run.
Synchronous for now; shaped to move into a Celery worker (PRD §3.9).
"""

import csv
import io
import json
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ValidationError
from app.models.attendance import AttendanceLog, AttendanceSession, AttendanceStatus
from app.models.device import Device
from app.models.device_event import DeviceEvent
from app.models.report import Report, ReportFormat, ReportStatus, ReportType
from app.models.student import Student
from app.services import audit as audit_service

Dataset = tuple[list[str], list[dict]]


# ------------------------------------------------- param helpers
def _req_date(params: dict, key: str = "date") -> date:
    if not params.get(key):
        raise ValidationError(f"'{key}' is required for this report")
    try:
        return date.fromisoformat(params[key])
    except ValueError as exc:
        raise ValidationError(f"'{key}' must be YYYY-MM-DD") from exc


def _req_session(params: dict) -> uuid.UUID:
    if not params.get("session_id"):
        raise ValidationError("'session_id' is required for this report")
    try:
        return uuid.UUID(str(params["session_id"]))
    except ValueError as exc:
        raise ValidationError("'session_id' must be a UUID") from exc


def _iso(value) -> str:
    return value.isoformat() if value is not None else ""


# ------------------------------------------------- datasets
async def _attendance_rows(
    db: AsyncSession, session_id: uuid.UUID, day: date, status: AttendanceStatus | None
) -> Dataset:
    filters = [AttendanceLog.session_id == session_id, AttendanceLog.date == day]
    if status is not None:
        filters.append(AttendanceLog.status == status)
    result = await db.execute(
        select(
            Student.admission_number,
            Student.full_name,
            AttendanceLog.status,
            AttendanceLog.check_time,
        )
        .join(AttendanceLog, AttendanceLog.student_id == Student.id)
        .where(*filters)
        .order_by(Student.full_name)
    )
    columns = ["admission_number", "full_name", "status", "check_time"]
    rows = [
        {
            "admission_number": adm,
            "full_name": name,
            "status": st.value,
            "check_time": _iso(ct),
        }
        for adm, name, st, ct in result
    ]
    return columns, rows


async def _daily_attendance(db: AsyncSession, params: dict) -> Dataset:
    return await _attendance_rows(db, _req_session(params), _req_date(params), None)


async def _absence(db: AsyncSession, params: dict) -> Dataset:
    return await _attendance_rows(
        db, _req_session(params), _req_date(params), AttendanceStatus.absent
    )


async def _late(db: AsyncSession, params: dict) -> Dataset:
    return await _attendance_rows(
        db, _req_session(params), _req_date(params), AttendanceStatus.late
    )


async def _school_summary(db: AsyncSession, params: dict) -> Dataset:
    day = _req_date(params)
    result = await db.execute(
        select(AttendanceSession.name, AttendanceLog.status, func.count())
        .join(AttendanceLog, AttendanceLog.session_id == AttendanceSession.id)
        .where(AttendanceLog.date == day)
        .group_by(AttendanceSession.name, AttendanceLog.status)
    )
    per_session: dict[str, dict] = {}
    for name, status, n in result:
        bucket = per_session.setdefault(
            name, {"session": name, "present": 0, "late": 0, "absent": 0, "excused": 0, "total": 0}
        )
        bucket[status.value] = n
        bucket["total"] += n
    columns = ["session", "present", "late", "absent", "excused", "total"]
    return columns, sorted(per_session.values(), key=lambda r: r["session"])


async def _device_activity(db: AsyncSession, params: dict) -> Dataset:
    result = await db.execute(
        select(
            Device.serial_number,
            Device.name,
            Device.online,
            Device.last_heartbeat_at,
            func.count(DeviceEvent.id),
        )
        .outerjoin(DeviceEvent, DeviceEvent.device_id == Device.id)
        .where(Device.deleted_at.is_(None))
        .group_by(
            Device.id, Device.serial_number, Device.name, Device.online, Device.last_heartbeat_at
        )
        .order_by(Device.serial_number)
    )
    columns = ["serial_number", "name", "online", "last_heartbeat_at", "events"]
    rows = [
        {
            "serial_number": serial,
            "name": name,
            "online": online,
            "last_heartbeat_at": _iso(hb),
            "events": events,
        }
        for serial, name, online, hb, events in result
    ]
    return columns, rows


_BUILDERS = {
    ReportType.daily_attendance: _daily_attendance,
    ReportType.absence: _absence,
    ReportType.late: _late,
    ReportType.school_summary: _school_summary,
    ReportType.device_activity: _device_activity,
}


# ------------------------------------------------- serializers
def _serialize(columns: list[str], rows: list[dict], fmt: ReportFormat) -> tuple[bytes, str, str]:
    if fmt == ReportFormat.csv:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(columns)
        for r in rows:
            writer.writerow([r.get(c, "") for c in columns])
        return buf.getvalue().encode(), "text/csv", "csv"

    if fmt == ReportFormat.json:
        payload = json.dumps({"columns": columns, "rows": rows}, default=str)
        return payload.encode(), "application/json", "json"

    # xlsx
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(columns)
    for r in rows:
        ws.append([r.get(c) for c in columns])
    out = io.BytesIO()
    wb.save(out)
    return (
        out.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "xlsx",
    )


# ------------------------------------------------- orchestration
async def generate_report(
    db: AsyncSession,
    *,
    report_type: ReportType,
    fmt: ReportFormat,
    params: dict,
    school_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Report:
    builder = _BUILDERS[report_type]
    # Validate params up front so bad input is a 422, not a "failed" run.
    columns, rows = await builder(db, params)

    report = Report(
        school_id=school_id,
        report_type=report_type,
        fmt=fmt,
        params=params,
        created_by=user_id,
        row_count=len(rows),
    )
    content, content_type, ext = _serialize(columns, rows, fmt)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    report.content = content
    report.content_type = content_type
    report.filename = f"{report_type.value}_{stamp}.{ext}"
    report.status = ReportStatus.ready
    db.add(report)
    await db.flush()
    await audit_service.record(
        db,
        "report.generate",
        entity_type="report",
        entity_id=report.id,
        details={"type": report_type.value, "fmt": fmt.value, "rows": report.row_count},
    )
    return report


async def get_report(db: AsyncSession, report_id: uuid.UUID) -> Report:
    from app.core.exceptions import NotFoundError

    report = await db.scalar(select(Report).where(Report.id == report_id))
    if report is None:
        raise NotFoundError("Report not found")
    return report


async def list_reports(db: AsyncSession) -> list[Report]:
    rows = await db.scalars(select(Report).order_by(Report.created_at.desc()))
    return list(rows)
