"""Class and stream endpoints (gated under students permissions)."""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, SchoolId, require_permission
from app.schemas.academics import ClassCreate, ClassOut, StreamCreate, StreamOut
from app.services import academics as academics_service

router = APIRouter(tags=["academics"])


@router.post(
    "/classes",
    response_model=ClassOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("students:manage"))],
)
async def create_class(body: ClassCreate, db: DbSession, school_id: SchoolId) -> ClassOut:
    klass = await academics_service.create_class(db, body, school_id=school_id)
    return ClassOut.model_validate(klass)


@router.get(
    "/classes",
    response_model=list[ClassOut],
    dependencies=[Depends(require_permission("students:read"))],
)
async def list_classes(db: DbSession, school_id: SchoolId) -> list[ClassOut]:
    return [ClassOut.model_validate(c) for c in await academics_service.list_classes(db)]


@router.post(
    "/streams",
    response_model=StreamOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("students:manage"))],
)
async def create_stream(body: StreamCreate, db: DbSession, school_id: SchoolId) -> StreamOut:
    stream = await academics_service.create_stream(db, body, school_id=school_id)
    return StreamOut.model_validate(stream)


@router.get(
    "/streams",
    response_model=list[StreamOut],
    dependencies=[Depends(require_permission("students:read"))],
)
async def list_streams(
    db: DbSession, school_id: SchoolId, class_id: uuid.UUID | None = None
) -> list[StreamOut]:
    streams = await academics_service.list_streams(db, class_id=class_id)
    return [StreamOut.model_validate(s) for s in streams]
