"""Location service. RLS-scoped to the current school."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.location import Location
from app.schemas.device import LocationCreate


async def create_location(
    db: AsyncSession, data: LocationCreate, *, school_id: uuid.UUID
) -> Location:
    existing = await db.scalar(
        select(Location).where(Location.name == data.name, Location.deleted_at.is_(None))
    )
    if existing is not None:
        raise ConflictError(f"Location '{data.name}' already exists")
    loc = Location(school_id=school_id, name=data.name, kind=data.kind)
    db.add(loc)
    await db.flush()
    return loc


async def list_locations(db: AsyncSession) -> list[Location]:
    rows = await db.scalars(
        select(Location).where(Location.deleted_at.is_(None)).order_by(Location.name)
    )
    return list(rows)


async def get_location(db: AsyncSession, location_id: uuid.UUID) -> Location:
    loc = await db.scalar(
        select(Location).where(Location.id == location_id, Location.deleted_at.is_(None))
    )
    if loc is None:
        raise NotFoundError("Location not found")
    return loc
