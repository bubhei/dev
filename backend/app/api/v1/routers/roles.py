"""Role & permission management (RBAC) — scoped to the current school.

System roles are global, read-only templates; a school's admins manage their own
custom roles here. Requires a school context (subdomain).
"""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, SchoolId, require_permission, require_super_admin
from app.schemas.role import (
    AllowedPermissionsOut,
    AllowedPermissionsUpdate,
    PermissionOut,
    RoleCreate,
    RoleOut,
    RoleUpdate,
)
from app.services import rbac as rbac_service
from app.services import role as role_service

router = APIRouter(prefix="/roles", tags=["roles"])


def _allowed_out(codes: set[str] | None) -> AllowedPermissionsOut:
    return AllowedPermissionsOut(
        restricted=codes is not None, allowed=sorted(codes) if codes else []
    )


@router.get(
    "/permissions",
    response_model=list[PermissionOut],
    dependencies=[Depends(require_permission("roles:read"))],
)
async def list_permissions(db: DbSession, school_id: SchoolId) -> list[PermissionOut]:
    return [PermissionOut.model_validate(p) for p in await role_service.list_permissions(db)]


@router.get(
    "/allowed-permissions",
    response_model=AllowedPermissionsOut,
    dependencies=[Depends(require_permission("roles:read"))],
)
async def get_allowed_permissions(db: DbSession, school_id: SchoolId) -> AllowedPermissionsOut:
    return _allowed_out(await rbac_service.get_allowed_codes(db, school_id))


@router.put(
    "/allowed-permissions",
    response_model=AllowedPermissionsOut,
    dependencies=[Depends(require_super_admin)],
)
async def set_allowed_permissions(
    body: AllowedPermissionsUpdate, db: DbSession, school_id: SchoolId
) -> AllowedPermissionsOut:
    await rbac_service.set_allowed_codes(
        db, school_id, set(body.allowed) if body.restricted else None
    )
    return _allowed_out(await rbac_service.get_allowed_codes(db, school_id))


@router.get(
    "",
    response_model=list[RoleOut],
    dependencies=[Depends(require_permission("roles:read"))],
)
async def list_roles(db: DbSession, school_id: SchoolId) -> list[RoleOut]:
    return [RoleOut.from_role(r) for r in await role_service.list_roles(db, school_id=school_id)]


@router.post(
    "",
    response_model=RoleOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("roles:manage"))],
)
async def create_role(body: RoleCreate, db: DbSession, school_id: SchoolId) -> RoleOut:
    role = await role_service.create_role(
        db, school_id=school_id, name=body.name, permission_codes=body.permissions
    )
    return RoleOut.from_role(role)


@router.patch(
    "/{role_id}",
    response_model=RoleOut,
    dependencies=[Depends(require_permission("roles:manage"))],
)
async def update_role(
    role_id: uuid.UUID, body: RoleUpdate, db: DbSession, school_id: SchoolId
) -> RoleOut:
    role = await role_service.update_role(
        db, role_id, school_id=school_id, name=body.name, permission_codes=body.permissions
    )
    return RoleOut.from_role(role)


@router.delete(
    "/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("roles:manage"))],
)
async def delete_role(role_id: uuid.UUID, db: DbSession, school_id: SchoolId) -> None:
    await role_service.delete_role(db, role_id, school_id=school_id)
