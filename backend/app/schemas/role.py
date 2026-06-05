"""Role & permission schemas (RBAC management)."""

import uuid

from pydantic import BaseModel, ConfigDict, Field


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    description: str


class RoleOut(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    is_system: bool
    school_id: uuid.UUID | None  # None => global system template
    permissions: list[str]

    @classmethod
    def from_role(cls, role) -> "RoleOut":
        return cls(
            id=role.id,
            slug=role.slug,
            name=role.name,
            is_system=role.is_system,
            school_id=role.school_id,
            permissions=sorted(p.code for p in role.permissions),
        )


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    permissions: list[str] | None = None


class RoleTemplateUpdate(BaseModel):
    permissions: list[str] = Field(default_factory=list)


class AllowedPermissionsOut(BaseModel):
    """A school's permission pool. restricted=False => the school may use any permission."""

    restricted: bool
    allowed: list[str]


class AllowedPermissionsUpdate(BaseModel):
    restricted: bool
    allowed: list[str] = Field(default_factory=list)
