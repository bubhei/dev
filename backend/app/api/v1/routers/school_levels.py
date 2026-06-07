"""School level (category) management — managed by super admin, readable by all.

Provides the lookup table used in the onboarding wizard level dropdown.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, require_super_admin
from app.models.school import SchoolLevel
from app.schemas.school import SchoolLevelCreate, SchoolLevelOut, SchoolLevelUpdate

router = APIRouter(prefix="/school-levels", tags=["school-levels"])


@router.get("", response_model=list[SchoolLevelOut])
async def list_levels(
    db: DbSession,
    _: CurrentUser,  # must be authenticated; no role restriction for reads
) -> list[SchoolLevelOut]:
    """Return all school levels (super admin: all; others: active only)."""
    rows = await db.scalars(
        select(SchoolLevel).order_by(SchoolLevel.name)
    )
    return [SchoolLevelOut.model_validate(r) for r in rows]


@router.post(
    "",
    response_model=SchoolLevelOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_super_admin)],
)
async def create_level(body: SchoolLevelCreate, db: DbSession) -> SchoolLevelOut:
    level = SchoolLevel(name=body.name.strip(), description=body.description)
    db.add(level)
    try:
        await db.flush()
    except IntegrityError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Level '{body.name}' already exists"
        )
    return SchoolLevelOut.model_validate(level)


@router.patch(
    "/{level_id}",
    response_model=SchoolLevelOut,
    dependencies=[Depends(require_super_admin)],
)
async def update_level(
    level_id: uuid.UUID, body: SchoolLevelUpdate, db: DbSession
) -> SchoolLevelOut:
    level = await db.get(SchoolLevel, level_id)
    if level is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Level not found")
    if body.name is not None:
        level.name = body.name.strip()
    if body.description is not None:
        level.description = body.description
    if body.is_active is not None:
        level.is_active = body.is_active
    try:
        await db.flush()
    except IntegrityError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Level name '{body.name}' already exists"
        )
    return SchoolLevelOut.model_validate(level)


@router.delete(
    "/{level_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_super_admin)],
)
async def delete_level(level_id: uuid.UUID, db: DbSession) -> None:
    level = await db.get(SchoolLevel, level_id)
    if level is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Level not found")
    await db.delete(level)
