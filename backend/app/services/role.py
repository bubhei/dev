"""Per-school role management (RBAC).

Global system roles (``school_id IS NULL``) are read-only templates shared by all
schools. A school's admins create and edit their own custom roles, choosing from
the global permission catalog. All operations here are scoped to one school.
"""

import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.permissions import DEFAULT_SCHOOL_ROLES, SUPER_ADMIN
from app.models.rbac import Permission, Role
from app.models.user import User
from app.services import rbac as rbac_service

_RESERVED_SLUGS = {SUPER_ADMIN}  # the platform super_admin slug is never a school role


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug[:50]


async def list_permissions(db: AsyncSession) -> list[Permission]:
    return list(await db.scalars(select(Permission).order_by(Permission.code)))


async def list_roles(db: AsyncSession, *, school_id: uuid.UUID) -> list[Role]:
    """The school's own roles (seeded copies of the defaults + custom roles)."""
    return list(
        await db.scalars(
            select(Role).where(Role.school_id == school_id).order_by(Role.name)
        )
    )


async def _validate_against_pool(db: AsyncSession, school_id: uuid.UUID, codes: list[str]) -> None:
    allowed = await rbac_service.get_allowed_codes(db, school_id)
    if allowed is None:
        return  # unrestricted
    extra = set(codes) - allowed
    if extra:
        raise ValidationError(
            f"Permission(s) not allowed for this school: {', '.join(sorted(extra))}"
        )


async def _load_permissions(db: AsyncSession, codes: list[str]) -> list[Permission]:
    unique = sorted(set(codes))
    perms = list(await db.scalars(select(Permission).where(Permission.code.in_(unique))))
    missing = set(unique) - {p.code for p in perms}
    if missing:
        raise ValidationError(f"Unknown permission(s): {', '.join(sorted(missing))}")
    return perms


async def create_role(
    db: AsyncSession, *, school_id: uuid.UUID, name: str, permission_codes: list[str]
) -> Role:
    slug = _slugify(name)
    if not slug:
        raise ValidationError("Role name must contain letters or numbers")
    if slug in _RESERVED_SLUGS:
        raise ValidationError(f"'{slug}' is a reserved system role name")
    existing = await db.scalar(
        select(Role).where(Role.school_id == school_id, Role.slug == slug)
    )
    if existing is not None:
        raise ConflictError(f"A role named '{name}' already exists")
    await _validate_against_pool(db, school_id, permission_codes)

    role = Role(school_id=school_id, slug=slug, name=name, is_system=False)
    role.permissions = await _load_permissions(db, permission_codes)
    db.add(role)
    await db.flush()
    return role


async def _get_editable_role(db: AsyncSession, role_id: uuid.UUID, school_id: uuid.UUID) -> Role:
    role = await db.scalar(select(Role).where(Role.id == role_id))
    if role is None:
        raise NotFoundError("Role not found")
    if role.is_system or role.school_id != school_id:
        # Global system templates (and other schools' roles) are not editable here.
        raise ValidationError("System roles cannot be modified")
    return role


async def update_role(
    db: AsyncSession,
    role_id: uuid.UUID,
    *,
    school_id: uuid.UUID,
    name: str | None = None,
    permission_codes: list[str] | None = None,
) -> Role:
    role = await _get_editable_role(db, role_id, school_id)
    if name is not None:
        role.name = name
    if permission_codes is not None:
        await _validate_against_pool(db, school_id, permission_codes)
        role.permissions = await _load_permissions(db, permission_codes)
    await db.flush()
    return role


# ----------------------------------------------------- global templates (super admin)
async def list_global_templates(db: AsyncSession) -> list[Role]:
    """The platform default roles new schools are seeded from (school_id NULL)."""
    return list(
        await db.scalars(
            select(Role)
            .where(Role.school_id.is_(None), Role.slug.in_(DEFAULT_SCHOOL_ROLES.keys()))
            .order_by(Role.name)
        )
    )


async def update_global_template(
    db: AsyncSession, role_id: uuid.UUID, *, permission_codes: list[str]
) -> Role:
    role = await db.scalar(select(Role).where(Role.id == role_id))
    if role is None or role.school_id is not None or role.slug not in DEFAULT_SCHOOL_ROLES:
        raise NotFoundError("Template role not found")
    role.permissions = await _load_permissions(db, permission_codes)
    await db.flush()
    return role


async def delete_role(db: AsyncSession, role_id: uuid.UUID, *, school_id: uuid.UUID) -> None:
    role = await _get_editable_role(db, role_id, school_id)
    in_use = await db.scalar(
        select(func.count())
        .select_from(User)
        .where(User.role_id == role.id, User.deleted_at.is_(None))
    )
    if in_use:
        raise ConflictError("Reassign the users on this role before deleting it")
    await db.delete(role)
    await db.flush()
