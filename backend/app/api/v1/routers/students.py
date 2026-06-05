"""Student endpoints: CRUD, CSV import, guardian links, consent."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile, status

from app.api.deps import DbSession, SchoolId, require_permission
from app.models.student import StudentStatus
from app.models.user import User
from app.schemas.common import Page
from app.schemas.consent import ConsentOut, ConsentUpdate
from app.schemas.guardian import (
    GuardianNotifyPaymentOut,
    StudentGuardianLink,
    StudentGuardianOut,
    StudentGuardianUpdate,
)
from app.schemas.student import ImportResult, StudentCreate, StudentOut, StudentUpdate
from app.services import billing as billing_service
from app.services import consent as consent_service
from app.services import student as student_service
from app.services import student_import

router = APIRouter(prefix="/students", tags=["students"])


@router.post(
    "",
    response_model=StudentOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("students:manage"))],
)
async def create_student(body: StudentCreate, db: DbSession, school_id: SchoolId) -> StudentOut:
    student = await student_service.create_student(db, body, school_id=school_id)
    return StudentOut.model_validate(student)


@router.get(
    "",
    response_model=Page[StudentOut],
    dependencies=[Depends(require_permission("students:read"))],
)
async def list_students(
    db: DbSession,
    school_id: SchoolId,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status_filter: StudentStatus | None = Query(None, alias="status"),
    class_id: uuid.UUID | None = None,
    stream_id: uuid.UUID | None = None,
    search: str | None = None,
) -> Page[StudentOut]:
    items, total = await student_service.list_students(
        db,
        limit=limit,
        offset=offset,
        status=status_filter,
        class_id=class_id,
        stream_id=stream_id,
        search=search,
    )
    return Page(
        items=[StudentOut.model_validate(s) for s in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/import",
    response_model=ImportResult,
    dependencies=[Depends(require_permission("students:manage"))],
)
async def import_students(db: DbSession, school_id: SchoolId, file: UploadFile) -> ImportResult:
    content = (await file.read()).decode("utf-8-sig")
    return await student_import.import_students_csv(db, content, school_id=school_id)


@router.get(
    "/{student_id}",
    response_model=StudentOut,
    dependencies=[Depends(require_permission("students:read"))],
)
async def get_student(student_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> StudentOut:
    student = await student_service.get_student(db, student_id)
    return StudentOut.model_validate(student)


@router.patch(
    "/{student_id}",
    response_model=StudentOut,
    dependencies=[Depends(require_permission("students:manage"))],
)
async def update_student(
    student_id: uuid.UUID, body: StudentUpdate, db: DbSession, school_id: SchoolId
) -> StudentOut:
    student = await student_service.update_student(db, student_id, body)
    return StudentOut.model_validate(student)


@router.delete(
    "/{student_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("students:manage"))],
)
async def delete_student(student_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> None:
    await student_service.delete_student(db, student_id)


# --------------------------------------------------- guardian links
@router.post(
    "/{student_id}/guardians",
    response_model=StudentGuardianOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("guardians:manage"))],
)
async def link_guardian(
    student_id: uuid.UUID, body: StudentGuardianLink, db: DbSession, school_id: SchoolId
) -> StudentGuardianOut:
    link = await student_service.link_guardian(db, student_id, body, school_id=school_id)
    return StudentGuardianOut.model_validate(link)


@router.get(
    "/{student_id}/guardians",
    response_model=list[StudentGuardianOut],
    dependencies=[Depends(require_permission("students:read"))],
)
async def list_student_guardians(
    student_id: uuid.UUID, db: DbSession, school_id: SchoolId
) -> list[StudentGuardianOut]:
    links = await student_service.list_student_guardians(db, student_id)
    return [StudentGuardianOut.model_validate(link) for link in links]


@router.patch(
    "/{student_id}/guardians/{guardian_id}",
    response_model=StudentGuardianOut,
    dependencies=[Depends(require_permission("guardians:manage"))],
)
async def update_guardian_link(
    student_id: uuid.UUID,
    guardian_id: uuid.UUID,
    body: StudentGuardianUpdate,
    db: DbSession,
    school_id: SchoolId,
) -> StudentGuardianOut:
    link = await student_service.update_link(
        db, student_id, guardian_id, body, school_id=school_id
    )
    return StudentGuardianOut.model_validate(link)


@router.delete(
    "/{student_id}/guardians/{guardian_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("guardians:manage"))],
)
async def unlink_guardian(
    student_id: uuid.UUID, guardian_id: uuid.UUID, db: DbSession, school_id: SchoolId
) -> None:
    await student_service.unlink_guardian(db, student_id, guardian_id)


@router.post(
    "/{student_id}/guardians/{guardian_id}/request-notify-payment",
    response_model=GuardianNotifyPaymentOut,
    status_code=status.HTTP_201_CREATED,
)
async def request_notify_payment(
    student_id: uuid.UUID,
    guardian_id: uuid.UUID,
    db: DbSession,
    school_id: SchoolId,
    actor: Annotated[User, Depends(require_permission("guardians:manage"))],
) -> GuardianNotifyPaymentOut:
    """Send the parent an M-Pesa STK push to enable this extra guardian's alerts.
    On a successful callback, the link's notify_enabled is turned on."""
    payment = await billing_service.initiate_guardian_notify_payment(
        db,
        student_id=student_id,
        guardian_id=guardian_id,
        school_id=school_id,
        user_id=actor.id,
    )
    return GuardianNotifyPaymentOut(
        payment_id=payment.id,
        status=payment.status.value,
        amount_kes=payment.amount_kes,
        phone=payment.phone,
        checkout_request_id=payment.provider_ref,
        failure_reason=payment.failure_reason,
    )


# --------------------------------------------------- consent
@router.get(
    "/{student_id}/consent",
    response_model=ConsentOut,
    dependencies=[Depends(require_permission("students:read"))],
)
async def get_consent(student_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> ConsentOut:
    consent = await consent_service.get_consent(db, student_id)
    return ConsentOut.model_validate(consent)


@router.put(
    "/{student_id}/consent",
    response_model=ConsentOut,
    dependencies=[Depends(require_permission("students:manage"))],
)
async def set_consent(
    student_id: uuid.UUID, body: ConsentUpdate, db: DbSession, school_id: SchoolId
) -> ConsentOut:
    consent = await consent_service.set_consent(db, student_id, body, school_id=school_id)
    return ConsentOut.model_validate(consent)
