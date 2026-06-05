"""Guardian endpoints."""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, SchoolId, require_permission
from app.schemas.guardian import GuardianCreate, GuardianOut
from app.services import guardian as guardian_service

router = APIRouter(prefix="/guardians", tags=["guardians"])


@router.post(
    "",
    response_model=GuardianOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("guardians:manage"))],
)
async def create_guardian(body: GuardianCreate, db: DbSession, school_id: SchoolId) -> GuardianOut:
    guardian = await guardian_service.create_guardian(db, body, school_id=school_id)
    return GuardianOut.model_validate(guardian)


@router.get(
    "",
    response_model=list[GuardianOut],
    dependencies=[Depends(require_permission("guardians:read"))],
)
async def list_guardians(db: DbSession, school_id: SchoolId) -> list[GuardianOut]:
    guardians = await guardian_service.list_guardians(db)
    return [GuardianOut.model_validate(g) for g in guardians]


@router.get(
    "/{guardian_id}",
    response_model=GuardianOut,
    dependencies=[Depends(require_permission("guardians:read"))],
)
async def get_guardian(guardian_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> GuardianOut:
    guardian = await guardian_service.get_guardian(db, guardian_id)
    return GuardianOut.model_validate(guardian)
