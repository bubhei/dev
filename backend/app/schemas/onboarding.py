"""Onboarding wizard request schemas."""

import re
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

_SUBDOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


class SchoolOnboardCreate(BaseModel):
    """Step 1 — basic school identity."""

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


class OnboardingProfileUpdate(BaseModel):
    """Step 2 — branding and contact info."""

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

    @model_validator(mode="before")
    @classmethod
    def _empty_strings_to_none(cls, values: Any) -> Any:
        """Frontend sends '' for unfilled optional fields — treat as absent."""
        if isinstance(values, dict):
            return {k: (None if v == "" else v) for k, v in values.items()}
        return values


class InviteAdminRequest(BaseModel):
    """Step 4 — first School Admin invite."""

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)


class OnboardingSchoolOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    subdomain: str
    onboarding_step: str
    keycloak_client_id: str | None
    primary_color: str
    secondary_color: str
    logo_url: str | None
    level_id: uuid.UUID | None


class OnboardingAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    keycloak_id: str | None
