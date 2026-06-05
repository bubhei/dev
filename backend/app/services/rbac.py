"""Per-school RBAC seeding and the allowed-permission pool.

Every school gets its own editable copies of the default roles. Users on the
legacy global default roles are migrated to their school's copy. The super admin
can restrict a school to a subset of permissions (the "allowed pool"); when a
school has no pool rows it is unrestricted.
"""

import uuid

from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import DEFAULT_SCHOOL_ROLES, permissions_for
from app.models.rbac import Permission, Role, role_permissions, school_permissions
from app.models.user import User


async def _template_perm_ids(db: AsyncSession, slug: str) -> list[uuid.UUID]:
    """Permission ids a new school's copy of `slug` should get: from the global
    template role if one exists, else from the code defaults."""
    template = await db.scalar(
        select(Role).where(Role.school_id.is_(None), Role.slug == slug)
    )
    if template is not None:
        rows = await db.execute(
            select(role_permissions.c.permission_id).where(
                role_permissions.c.role_id == template.id
            )
        )
        return [r[0] for r in rows]
    return await _perm_ids_for_codes(db, permissions_for(slug))


async def _perm_ids_for_codes(db: AsyncSession, codes: set[str]) -> list[uuid.UUID]:
    if not codes:
        return []
    rows = await db.execute(
        select(Permission.id, Permission.code).where(Permission.code.in_(codes))
    )
    return [r.id for r in rows]


async def seed_school_roles(db: AsyncSession, school_id: uuid.UUID) -> None:
    """Idempotently give a school editable copies of the default roles, and move
    any of its users off the legacy global default roles onto those copies."""
    existing = {
        r.slug: r
        for r in await db.scalars(select(Role).where(Role.school_id == school_id))
    }

    for slug, name in DEFAULT_SCHOOL_ROLES.items():
        if slug in existing:
            continue
        role = Role(school_id=school_id, slug=slug, name=name, is_system=False)
        db.add(role)
        await db.flush()
        for pid in await _template_perm_ids(db, slug):
            await db.execute(
                role_permissions.insert().values(role_id=role.id, permission_id=pid)
            )
        existing[slug] = role

    # Migrate users on a legacy global default role to this school's copy.
    global_roles = {
        r.id: r.slug
        for r in await db.scalars(
            select(Role).where(
                Role.school_id.is_(None), Role.slug.in_(DEFAULT_SCHOOL_ROLES.keys())
            )
        )
    }
    if global_roles:
        users = await db.scalars(
            select(User).where(
                User.school_id == school_id, User.role_id.in_(global_roles.keys())
            )
        )
        for u in users:
            slug = global_roles[u.role_id]
            if slug in existing:
                u.role_id = existing[slug].id
    await db.flush()


# ----------------------------------------------------- allowed-permission pool
async def get_allowed_codes(db: AsyncSession, school_id: uuid.UUID) -> set[str] | None:
    """The codes a school may use, or None if unrestricted (no pool configured)."""
    rows = await db.execute(
        select(Permission.code)
        .join(school_permissions, school_permissions.c.permission_id == Permission.id)
        .where(school_permissions.c.school_id == school_id)
    )
    codes = {r.code for r in rows}
    return codes or None


async def set_allowed_codes(
    db: AsyncSession, school_id: uuid.UUID, codes: set[str] | None
) -> None:
    """Replace a school's allowed pool. None/empty => unrestricted (clear rows)."""
    await db.execute(
        delete(school_permissions).where(school_permissions.c.school_id == school_id)
    )
    if codes:
        pids = await _perm_ids_for_codes(db, codes)
        if pids:
            await db.execute(
                insert(school_permissions),
                [{"school_id": school_id, "permission_id": pid} for pid in pids],
            )
    await db.flush()
