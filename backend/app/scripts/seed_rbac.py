"""Seed the RBAC catalog and a bootstrap super admin.

Idempotent and additive: re-running adds any new permissions/roles but never
removes admin customizations. Runs over the ADMIN (owner) connection.

The super admin user is created without a Keycloak ID (keycloak_id=None).
On first KC login the backend links the account by email. After that, set
SUPERADMIN_KEYCLOAK_ID in .env and re-run this seed to persist the link.

Usage:  uv run python -m app.scripts.seed_rbac
"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.permissions import PERMISSIONS, ROLES, SUPER_ADMIN, permissions_for
from app.models.rbac import Permission, Role, role_permissions
from app.models.school import School
from app.models.user import User
from app.services import rbac as rbac_service


async def _seed_permissions(db: AsyncSession) -> dict[str, Permission]:
    existing = {p.code: p for p in (await db.scalars(select(Permission))).all()}
    for code, desc in PERMISSIONS.items():
        if code not in existing:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            existing[code] = perm
        elif existing[code].description != desc:
            existing[code].description = desc
    await db.flush()
    return existing


async def _seed_roles(db: AsyncSession, perms: dict[str, Permission]) -> None:
    existing = {r.slug: r for r in (await db.scalars(select(Role))).all()}

    pair_rows = await db.execute(
        select(role_permissions.c.role_id, role_permissions.c.permission_id)
    )
    existing_pairs = {(r.role_id, r.permission_id) for r in pair_rows}

    for slug, name in ROLES.items():
        role = existing.get(slug)
        if role is not None:
            continue
        role = Role(slug=slug, name=name, is_system=True)
        db.add(role)
        await db.flush()
        existing[slug] = role
        for code in permissions_for(slug):
            pid = perms[code].id
            if (role.id, pid) not in existing_pairs:
                await db.execute(
                    role_permissions.insert().values(role_id=role.id, permission_id=pid)
                )
                existing_pairs.add((role.id, pid))


async def _seed_super_admin(db: AsyncSession) -> None:
    super_role = await db.scalar(select(Role).where(Role.slug == SUPER_ADMIN))
    email = settings.SUPERADMIN_EMAIL.lower()
    existing = await db.scalar(select(User).where(User.email == email, User.school_id.is_(None)))
    if existing is not None:
        # If SUPERADMIN_KEYCLOAK_ID is configured, link the KC account.
        kc_id = getattr(settings, "SUPERADMIN_KEYCLOAK_ID", "") or ""
        if kc_id and existing.keycloak_id != kc_id:
            existing.keycloak_id = kc_id
            print(f"  linked super admin '{email}' to KC user {kc_id}")
        else:
            print(f"  super admin '{email}' already exists")
        return

    kc_id = getattr(settings, "SUPERADMIN_KEYCLOAK_ID", "") or None
    db.add(
        User(
            school_id=None,
            role_id=super_role.id,
            email=email,
            full_name="Platform Super Admin",
            keycloak_id=kc_id,  # None until linked in Keycloak
        )
    )
    print(f"  created super admin '{email}' (keycloak_id={'set' if kc_id else 'pending KC setup'})")


async def seed() -> None:
    engine = create_async_engine(settings.admin_database_url, future=True)
    sessionmaker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with sessionmaker() as db:
        print("Seeding RBAC...")
        perms = await _seed_permissions(db)
        await _seed_roles(db, perms)
        await _seed_super_admin(db)
        schools = await db.scalars(select(School).where(School.deleted_at.is_(None)))
        for school in schools:
            await rbac_service.seed_school_roles(db, school.id)
        await db.commit()
        print("Done.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
