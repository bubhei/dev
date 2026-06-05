"""Device and location schemas."""

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.device import DeviceStatus
from app.models.location import LocationKind


class LocationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: LocationKind = LocationKind.gate


class LocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: LocationKind


class DeviceCreate(BaseModel):
    serial_number: str = Field(min_length=1, max_length=100)
    name: str = Field(default="", max_length=120)
    firmware_version: str = Field(default="", max_length=50)
    location_id: uuid.UUID | None = None


class DeviceUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    firmware_version: str | None = Field(default=None, max_length=50)
    location_id: uuid.UUID | None = None


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    serial_number: str
    name: str
    firmware_version: str
    ip_address: str | None
    location_id: uuid.UUID | None
    status: DeviceStatus
    online: bool


class DeviceWithKey(DeviceOut):
    """Returned only at registration / key rotation; the key is shown once."""

    api_key: str
