"""School management schemas — extended with SaaS branding fields."""

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.school import OnboardingStep, SchoolStatus

_SUBDOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


# ---------------------------------------------------------------- school levels

class SchoolLevelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    is_active: bool


class SchoolLevelCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(None, max_length=255)


class SchoolLevelUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=100)
    description: str | None = Field(None, max_length=255)
    is_active: bool | None = None


# ---------------------------------------------------------------- schools

class SchoolCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    subdomain: str = Field(min_length=2, max_length=63)
    timezone: str = "Africa/Nairobi"
    level_id: uuid.UUID | None = None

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
    # Level / category
    level_id: uuid.UUID | None
    level: SchoolLevelOut | None
    # Branding
    logo_url: str | None
    favicon_url: str | None
    primary_color: str
    secondary_color: str
    tagline: str | None
    support_email: str | None
    support_phone: str | None
    website: str | None
    address: str | None
    country: str
    currency: str
    # Onboarding
    onboarding_step: OnboardingStep
    onboarded_at: datetime | None
    keycloak_client_id: str | None


class SchoolBrandingUpdate(BaseModel):
    """Partial update for branding fields (Step 2 of onboarding wizard)."""

    logo_url: str | None = Field(None, max_length=512)
    favicon_url: str | None = Field(None, max_length=512)
    primary_color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    secondary_color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    tagline: str | None = Field(None, max_length=255)
    support_email: EmailStr | None = None
    support_phone: str | None = Field(None, max_length=20)
    website: str | None = Field(None, max_length=255)
    address: str | None = None
    country: str | None = Field(None, min_length=2, max_length=2)
    currency: str | None = Field(None, min_length=3, max_length=3)
