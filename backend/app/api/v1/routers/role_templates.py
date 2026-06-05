"""Global role templates (platform scope) — what new schools are seeded from.

Super-admin only and tenant-independent (no subdomain): editing a template
changes the baseline every newly created school starts with.
"""

import uuid

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_super_admin
from app.schemas.role import PermissionOut, RoleOut, RoleTemplateUpdate
from app.services import role as role_service

router = APIRouter(
    prefix="/role-templates",
    tags=["roles"],
    dependencies=[Depends(require_super_admin)],
)


@router.get("/permissions", response_model=list[PermissionOut])
async def template_permissions(db: DbSession) -> list[PermissionOut]:
    return [PermissionOut.model_validate(p) for p in await role_service.list_permissions(db)]


@router.get("", response_model=list[RoleOut])
async def list_templates(db: DbSession) -> list[RoleOut]:
    return [RoleOut.from_role(r) for r in await role_service.list_global_templates(db)]


@router.patch("/{role_id}", response_model=RoleOut)
async def update_template(role_id: uuid.UUID, body: RoleTemplateUpdate, db: DbSession) -> RoleOut:
    role = await role_service.update_global_template(db, role_id, permission_codes=body.permissions)
    return RoleOut.from_role(role)
