"""Auth response schemas — simplified for Keycloak delegation.

Keycloak issues and manages tokens. The backend exposes only /auth/me
(returns the DB user profile) and /auth/logout (audit trail).
"""

import uuid

from pydantic import BaseModel, ConfigDict, EmailStr


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    school_id: uuid.UUID | None
    role: str
    permissions: list[str]
    is_active: bool

    @classmethod
    def from_user(cls, user) -> "UserOut":
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            school_id=user.school_id,
            role=user.role.slug,
            permissions=sorted(user.permission_codes),
            is_active=user.is_active,
        )


class LogoutRequest(BaseModel):
    keycloak_session_id: str | None = None
