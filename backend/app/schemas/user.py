"""User management schemas (admin-facing create/list)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=255)
    role_slug: str = Field(description="Role to assign, e.g. 'teacher'")


class UserUpdate(BaseModel):
    """Admin edit of a school user: activate/deactivate and/or change role."""

    is_active: bool | None = None
    role_slug: str | None = None


class PasswordResetResult(BaseModel):
    """Returned once when an admin resets a user's password."""

    user_id: uuid.UUID
    email: EmailStr
    temporary_password: str


class SchoolBrief(BaseModel):
    id: uuid.UUID
    name: str
    subdomain: str


class UserSearchResult(BaseModel):
    """A user matched by the platform-wide super-admin search, with their school."""

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    school: SchoolBrief | None  # None => platform user (no tenant)


class ActiveUserOut(BaseModel):
    """A row in the platform-wide active-users directory."""

    id: uuid.UUID
    email: str  # display-only; not validated so legacy addresses never break the list
    full_name: str
    role: str
    is_active: bool
    school: SchoolBrief | None
    signed_in: bool  # has a live (non-expired, non-revoked) session
    session_count: int
    online: bool  # last_seen within the online window
    last_seen_at: datetime | None
    last_login: datetime | None  # most recent active session start

    @classmethod
    def from_row(cls, row) -> "ActiveUserOut":
        u, s = row.user, row.school
        return cls(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role.slug,
            is_active=u.is_active,
            school=SchoolBrief(id=s.id, name=s.name, subdomain=s.subdomain) if s else None,
            signed_in=row.signed_in,
            session_count=row.session_count,
            online=row.online,
            last_seen_at=u.last_seen_at,
            last_login=row.last_login,
        )


class ActiveUserSummary(BaseModel):
    total_active: int
    signed_in: int
    online: int


class UserAccessUpdate(BaseModel):
    is_active: bool


class UserAccessOut(BaseModel):
    id: uuid.UUID
    email: str
    is_active: bool
