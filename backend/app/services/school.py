"""School (tenant) management service. Platform-level; schools is a global table."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.models.school import School
from app.schemas.school import SchoolCreate
from app.services import rbac as rbac_service


async def create_school(db: AsyncSession, data: SchoolCreate) -> School:
    existing = await db.scalar(select(School).where(School.subdomain == data.subdomain))
    if existing is not None:
        raise ConflictError(f"Subdomain '{data.subdomain}' is already taken")
    school = School(
        name=data.name,
        subdomain=data.subdomain,
        timezone=data.timezone,
        level_id=getattr(data, "level_id", None),
    )
    db.add(school)
    try:
        await db.flush()
    except IntegrityError as exc:  # race on the unique constraint
        raise ConflictError(f"Subdomain '{data.subdomain}' is already taken") from exc
    # Give the new school its own editable copies of the default roles.
    await rbac_service.seed_school_roles(db, school.id)
    return school


async def list_schools(db: AsyncSession) -> list[School]:
    result = await db.scalars(
        select(School).where(School.deleted_at.is_(None)).order_by(School.name)
    )
    return list(result)
