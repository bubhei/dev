"""Report endpoints: create a run, list, get metadata, download the file."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, SchoolId, require_permission
from app.models.user import User
from app.schemas.report import ReportCreate, ReportOut
from app.services import audit as audit_service
from app.services import report as report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
async def create_report(
    body: ReportCreate,
    db: DbSession,
    school_id: SchoolId,
    user: Annotated[User, Depends(require_permission("reports:generate"))],
) -> ReportOut:
    report = await report_service.generate_report(
        db,
        report_type=body.report_type,
        fmt=body.fmt,
        params=body.params,
        school_id=school_id,
        user_id=user.id,
    )
    return ReportOut.model_validate(report)


@router.get(
    "",
    response_model=list[ReportOut],
    dependencies=[Depends(require_permission("reports:read"))],
)
async def list_reports(db: DbSession, school_id: SchoolId) -> list[ReportOut]:
    return [ReportOut.model_validate(r) for r in await report_service.list_reports(db)]


@router.get(
    "/{report_id}",
    response_model=ReportOut,
    dependencies=[Depends(require_permission("reports:read"))],
)
async def get_report(report_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> ReportOut:
    return ReportOut.model_validate(await report_service.get_report(db, report_id))


@router.get(
    "/{report_id}/download",
    dependencies=[Depends(require_permission("reports:read"))],
)
async def download_report(report_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> Response:
    report = await report_service.get_report(db, report_id)
    if report.content is None:
        # not ready / failed -> nothing to download
        return Response(status_code=status.HTTP_409_CONFLICT)
    await audit_service.record(db, "report.download", entity_type="report", entity_id=report.id)
    return Response(
        content=report.content,
        media_type=report.content_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{report.filename}"'},
    )
