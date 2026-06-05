"""Admin device & location management (RBAC-gated)."""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, SchoolId, require_permission
from app.schemas.device import (
    DeviceCreate,
    DeviceOut,
    DeviceUpdate,
    DeviceWithKey,
    LocationCreate,
    LocationOut,
)
from app.services import device as device_service
from app.services import location as location_service

router = APIRouter(tags=["devices"])


# ------------------------------------------------------ locations
@router.post(
    "/locations",
    response_model=LocationOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("devices:manage"))],
)
async def create_location(body: LocationCreate, db: DbSession, school_id: SchoolId) -> LocationOut:
    loc = await location_service.create_location(db, body, school_id=school_id)
    return LocationOut.model_validate(loc)


@router.get(
    "/locations",
    response_model=list[LocationOut],
    dependencies=[Depends(require_permission("devices:read"))],
)
async def list_locations(db: DbSession, school_id: SchoolId) -> list[LocationOut]:
    return [LocationOut.model_validate(loc) for loc in await location_service.list_locations(db)]


# ------------------------------------------------------ devices
def _with_key(device, full_key: str) -> DeviceWithKey:
    base = DeviceOut.model_validate(device)
    return DeviceWithKey(**base.model_dump(), api_key=full_key)


@router.post(
    "/devices",
    response_model=DeviceWithKey,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("devices:manage"))],
)
async def register_device(body: DeviceCreate, db: DbSession, school_id: SchoolId) -> DeviceWithKey:
    device, full_key = await device_service.register_device(db, body, school_id=school_id)
    return _with_key(device, full_key)


@router.get(
    "/devices",
    response_model=list[DeviceOut],
    dependencies=[Depends(require_permission("devices:read"))],
)
async def list_devices(db: DbSession, school_id: SchoolId) -> list[DeviceOut]:
    return [DeviceOut.model_validate(d) for d in await device_service.list_devices(db)]


@router.get(
    "/devices/{device_id}",
    response_model=DeviceOut,
    dependencies=[Depends(require_permission("devices:read"))],
)
async def get_device(device_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> DeviceOut:
    return DeviceOut.model_validate(await device_service.get_device(db, device_id))


@router.patch(
    "/devices/{device_id}",
    response_model=DeviceOut,
    dependencies=[Depends(require_permission("devices:manage"))],
)
async def update_device(
    device_id: uuid.UUID, body: DeviceUpdate, db: DbSession, school_id: SchoolId
) -> DeviceOut:
    return DeviceOut.model_validate(await device_service.update_device(db, device_id, body))


@router.post(
    "/devices/{device_id}/revoke",
    response_model=DeviceOut,
    dependencies=[Depends(require_permission("devices:manage"))],
)
async def revoke_device(device_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> DeviceOut:
    return DeviceOut.model_validate(await device_service.revoke_device(db, device_id))


@router.post(
    "/devices/{device_id}/rotate-key",
    response_model=DeviceWithKey,
    dependencies=[Depends(require_permission("devices:manage"))],
)
async def rotate_key(device_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> DeviceWithKey:
    device, full_key = await device_service.rotate_api_key(db, device_id)
    return _with_key(device, full_key)
