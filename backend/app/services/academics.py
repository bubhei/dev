"""Class and stream service. All access is RLS-scoped to the current school."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.academics import SchoolClass, Stream
from app.schemas.academics import ClassCreate, StreamCreate


async def create_class(db: AsyncSession, data: ClassCreate, *, school_id: uuid.UUID) -> SchoolClass:
    existing = await db.scalar(
        select(SchoolClass).where(SchoolClass.name == data.name, SchoolClass.deleted_at.is_(None))
    )
    if existing is not None:
        raise ConflictError(f"Class '{data.name}' already exists")
    obj = SchoolClass(school_id=school_id, name=data.name)
    db.add(obj)
    await db.flush()
    return obj


async def list_classes(db: AsyncSession) -> list[SchoolClass]:
    result = await db.scalars(
        select(SchoolClass).where(SchoolClass.deleted_at.is_(None)).order_by(SchoolClass.name)
    )
    return list(result)


async def create_stream(db: AsyncSession, data: StreamCreate, *, school_id: uuid.UUID) -> Stream:
    klass = await db.scalar(
        select(SchoolClass).where(SchoolClass.id == data.class_id, SchoolClass.deleted_at.is_(None))
    )
    if klass is None:
        raise NotFoundError("Class not found")
    existing = await db.scalar(
        select(Stream).where(
            Stream.class_id == data.class_id,
            Stream.name == data.name,
            Stream.deleted_at.is_(None),
        )
    )
    if existing is not None:
        raise ConflictError(f"Stream '{data.name}' already exists for this class")
    obj = Stream(school_id=school_id, class_id=data.class_id, name=data.name)
    db.add(obj)
    await db.flush()
    return obj


async def list_streams(db: AsyncSession, *, class_id: uuid.UUID | None = None) -> list[Stream]:
    query = select(Stream).where(Stream.deleted_at.is_(None))
    if class_id is not None:
        query = query.where(Stream.class_id == class_id)
    result = await db.scalars(query.order_by(Stream.name))
    return list(result)
