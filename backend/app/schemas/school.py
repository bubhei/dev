"""School management schemas."""

import re
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.school import SchoolStatus

_SUBDOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


class SchoolCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    subdomain: str = Field(min_length=2, max_length=63)
    timezone: str = "Africa/Nairobi"

    @field_validator("subdomain")
    @classmethod
    def _valid_subdomain(cls, v: str) -> str:
        v = v.lower().strip()
        if not _SUBDOMAIN_RE.match(v):
            raise ValueError("subdomain must be a valid DNS label (a-z, 0-9, hyphen)")
        return v


class SchoolOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    subdomain: str
    status: SchoolStatus
    timezone: str
