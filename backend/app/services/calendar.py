"""School calendar service: holidays + the school-day rule.

A day is a school day if it is a weekday (Mon-Fri) and not a recorded holiday.
The absence sweep uses this so it never marks students absent on weekends or
closures (PRD §3.7).
"""

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.models.calendar import Holiday
from app.schemas.attendance import HolidayCreate

_WEEKEND = {5, 6}  # Sat, Sun


async def create_holiday(db: AsyncSession, data: HolidayCreate, *, school_id: uuid.UUID) -> Holiday:
    existing = await db.scalar(
        select(Holiday).where(Holiday.date == data.date, Holiday.deleted_at.is_(None))
    )
    if existing is not None:
        raise ConflictError(f"A holiday on {data.date} already exists")
    holiday = Holiday(school_id=school_id, date=data.date, name=data.name)
    db.add(holiday)
    await db.flush()
    return holiday


async def list_holidays(db: AsyncSession) -> list[Holiday]:
    rows = await db.scalars(
        select(Holiday).where(Holiday.deleted_at.is_(None)).order_by(Holiday.date)
    )
    return list(rows)


async def is_school_day(db: AsyncSession, day: date) -> bool:
    if day.weekday() in _WEEKEND:
        return False
    holiday = await db.scalar(
        select(Holiday).where(Holiday.date == day, Holiday.deleted_at.is_(None))
    )
    return holiday is None
