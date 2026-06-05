"""Device management service. RLS-scoped to the current school.

Registration and key rotation return the full API key exactly once; only its
key_id and an Argon2 hash of the secret are persisted.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.device import Device, DeviceStatus
from app.models.location import Location
from app.schemas.device import DeviceCreate, DeviceUpdate
from app.services import audit as audit_service


async def _check_location(db: AsyncSession, location_id: uuid.UUID | None) -> None:
    if location_id is None:
        return
    loc = await db.scalar(
        select(Location).where(Location.id == location_id, Location.deleted_at.is_(None))
    )
    if loc is None:
        raise ValidationError("location_id does not exist")


async def register_device(
    db: AsyncSession, data: DeviceCreate, *, school_id: uuid.UUID
) -> tuple[Device, str]:
    existing = await db.scalar(
        select(Device).where(
            Device.serial_number == data.serial_number, Device.deleted_at.is_(None)
        )
    )
    if existing is not None:
        raise ConflictError(f"Device serial '{data.serial_number}' is already registered")
    await _check_location(db, data.location_id)

    key_id, secret, full_key = security.generate_device_api_key()
    device = Device(
        school_id=school_id,
        serial_number=data.serial_number,
        name=data.name,
        firmware_version=data.firmware_version,
        location_id=data.location_id,
        api_key_id=key_id,
        api_key_hash=security.hash_password(secret),
    )
    db.add(device)
    try:
        await db.flush()
    except IntegrityError as exc:
        # The serial is globally unique; another school may already own it
        # (invisible to this tenant's pre-check under RLS).
        await db.rollback()
        raise ConflictError(f"Device serial '{data.serial_number}' is already registered") from exc
    await audit_service.record(
        db,
        "device.register",
        entity_type="device",
        entity_id=device.id,
        details={"serial_number": device.serial_number},
    )
    return device, full_key


async def get_device(db: AsyncSession, device_id: uuid.UUID) -> Device:
    device = await db.scalar(
        select(Device).where(Device.id == device_id, Device.deleted_at.is_(None))
    )
    if device is None:
        raise NotFoundError("Device not found")
    return device


async def list_devices(db: AsyncSession) -> list[Device]:
    rows = await db.scalars(
        select(Device).where(Device.deleted_at.is_(None)).order_by(Device.serial_number)
    )
    return list(rows)


async def update_device(db: AsyncSession, device_id: uuid.UUID, data: DeviceUpdate) -> Device:
    device = await get_device(db, device_id)
    fields = data.model_dump(exclude_unset=True)
    if "location_id" in fields:
        await _check_location(db, fields["location_id"])
    for key, value in fields.items():
        setattr(device, key, value)
    await db.flush()
    return device


async def revoke_device(db: AsyncSession, device_id: uuid.UUID) -> Device:
    device = await get_device(db, device_id)
    device.status = DeviceStatus.revoked
    device.online = False
    await db.flush()
    await audit_service.record(db, "device.revoke", entity_type="device", entity_id=device.id)
    return device


async def rotate_api_key(db: AsyncSession, device_id: uuid.UUID) -> tuple[Device, str]:
    device = await get_device(db, device_id)
    key_id, secret, full_key = security.generate_device_api_key()
    device.api_key_id = key_id
    device.api_key_hash = security.hash_password(secret)
    await db.flush()
    return device, full_key
