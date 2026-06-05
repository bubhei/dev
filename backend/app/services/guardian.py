"""Guardian service. RLS-scoped; deduped by normalized phone per school."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.guardian import Guardian
from app.schemas.guardian import GuardianCreate


async def create_guardian(
    db: AsyncSession, data: GuardianCreate, *, school_id: uuid.UUID
) -> Guardian:
    # phone is already normalized to E.164 by the schema validator.
    existing = await db.scalar(
        select(Guardian).where(Guardian.phone == data.phone, Guardian.deleted_at.is_(None))
    )
    if existing is not None:
        raise ConflictError(f"A guardian with phone '{data.phone}' already exists")
    guardian = Guardian(
        school_id=school_id,
        name=data.name,
        phone=data.phone,
        email=data.email,
        relationship=data.relationship,
        preferred_method=data.preferred_method,
    )
    db.add(guardian)
    await db.flush()
    return guardian


async def get_guardian(db: AsyncSession, guardian_id: uuid.UUID) -> Guardian:
    guardian = await db.scalar(
        select(Guardian).where(Guardian.id == guardian_id, Guardian.deleted_at.is_(None))
    )
    if guardian is None:
        raise NotFoundError("Guardian not found")
    return guardian


async def list_guardians(db: AsyncSession) -> list[Guardian]:
    rows = await db.scalars(
        select(Guardian).where(Guardian.deleted_at.is_(None)).order_by(Guardian.name)
    )
    return list(rows)
