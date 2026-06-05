"""User management service (admin-facing). All access is RLS-scoped per school."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, nullslast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.security import generate_temp_password, hash_password
from app.models.rbac import Role
from app.models.school import School
from app.models.session import Session
from app.models.user import SUPER_ADMIN_SLUG, User
from app.schemas.user import UserCreate, UserUpdate
from app.services import audit as audit_service
from app.services.auth import revoke_all_for_user


async def _resolve_role(db: AsyncSession, slug: str, school_id: uuid.UUID) -> Role | None:
    """Resolve a role slug within a school: the school's own custom role takes
    precedence over a global system template of the same slug."""
    return await db.scalar(
        select(Role)
        .where(Role.slug == slug, or_(Role.school_id == school_id, Role.school_id.is_(None)))
        # school-specific (school_id IS NULL == False) sorts before global (True)
        .order_by(Role.school_id.is_(None))
    )


async def create_user(db: AsyncSession, data: UserCreate, *, school_id: uuid.UUID) -> User:
    if data.role_slug == SUPER_ADMIN_SLUG:
        raise ValidationError("Cannot assign the super_admin role to a school user")

    role = await _resolve_role(db, data.role_slug, school_id)
    if role is None:
        raise ValidationError(f"Unknown role '{data.role_slug}'")

    email = data.email.lower()
    existing = await db.scalar(
        select(User).where(
            User.email == email, User.school_id == school_id, User.deleted_at.is_(None)
        )
    )
    if existing is not None:
        raise ConflictError(f"A user with email '{email}' already exists in this school")

    user = User(
        school_id=school_id,
        email=email,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
    )
    # Assign the already-loaded role (its permissions were eager-loaded above),
    # so serializing the response never triggers an async lazy load.
    user.role = role
    db.add(user)
    await db.flush()
    return user


async def update_user(
    db: AsyncSession,
    user_id: uuid.UUID,
    data: UserUpdate,
    *,
    school_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> User:
    """Activate/deactivate and/or change a school user's role."""
    if user_id == actor_id:
        # Prevent self-lockout (deactivating) and self-privilege-changes.
        raise ValidationError("You cannot modify your own account here")

    user = await db.scalar(
        select(User).where(
            User.id == user_id, User.school_id == school_id, User.deleted_at.is_(None)
        )
    )
    if user is None:
        raise NotFoundError("User not found")

    fields = data.model_dump(exclude_unset=True)

    if "role_slug" in fields and fields["role_slug"] is not None:
        slug = fields["role_slug"]
        if slug == SUPER_ADMIN_SLUG:
            raise ValidationError("Cannot assign the super_admin role to a school user")
        role = await _resolve_role(db, slug, school_id)
        if role is None:
            raise ValidationError(f"Unknown role '{slug}'")
        user.role = role  # eager-loaded permissions; safe to serialize

    if "is_active" in fields and fields["is_active"] is not None:
        user.is_active = fields["is_active"]
        if not user.is_active:
            await revoke_all_for_user(db, user.id)  # log the user out everywhere

    await db.flush()
    await audit_service.record(
        db, "user.update", entity_type="user", entity_id=user.id, details=fields
    )
    return user


async def reset_password(
    db: AsyncSession, user_id: uuid.UUID, *, school_id: uuid.UUID
) -> tuple[User, str]:
    """Admin action: issue a new temporary password and revoke active sessions.

    Returns the user and the plaintext temp password (shown once). The user must
    change it at next login (``must_change_password``).
    """
    user = await db.scalar(
        select(User).where(
            User.id == user_id, User.school_id == school_id, User.deleted_at.is_(None)
        )
    )
    if user is None:
        raise NotFoundError("User not found")

    temp_password = generate_temp_password()
    user.hashed_password = hash_password(temp_password)
    user.must_change_password = True
    # Force re-authentication everywhere: existing refresh tokens stop working.
    await revoke_all_for_user(db, user.id)
    await db.flush()
    await audit_service.record(
        db, "user.reset_password", entity_type="user", entity_id=user.id
    )
    return user, temp_password


async def search_users_global(
    db: AsyncSession,
    *,
    q: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    limit: int = 20,
) -> list[tuple[User, School | None]]:
    """Find users across ALL schools by email/name, optionally filtered by role
    and active status. Super-admin only — relies on the caller's RLS-bypass to
    see every tenant's users. Returns [] if no criterion is supplied (so it never
    dumps the entire user base)."""
    has_q = bool(q and len(q.strip()) >= 2)
    if not has_q and not role and is_active is None:
        return []

    conditions = [User.deleted_at.is_(None)]
    if has_q:
        pattern = f"%{q.lower().strip()}%"
        conditions.append(
            or_(func.lower(User.email).like(pattern), func.lower(User.full_name).like(pattern))
        )
    if is_active is not None:
        conditions.append(User.is_active.is_(is_active))

    stmt = select(User, School).outerjoin(School, User.school_id == School.id)
    if role:
        stmt = stmt.join(Role, User.role_id == Role.id).where(Role.slug == role)
    stmt = stmt.where(*conditions).order_by(User.email).limit(limit)
    rows = (await db.execute(stmt)).all()
    return [(row[0], row[1]) for row in rows]


async def list_users(db: AsyncSession, *, school_id: uuid.UUID) -> list[User]:
    # Filter by school explicitly: RLS scopes this for normal roles, but a super
    # admin bypasses RLS, so without this they'd see every school's users.
    result = await db.scalars(
        select(User)
        .where(User.school_id == school_id, User.deleted_at.is_(None))
        .order_by(User.email)
    )
    return list(result)


async def set_user_active(
    db: AsyncSession, user_id: uuid.UUID, *, active: bool, actor_id: uuid.UUID
) -> User:
    """Super-admin, cross-tenant access control: revoke (deactivate) or restore a
    user anywhere. Revoking also kills their sessions so they're logged out now."""
    if user_id == actor_id:
        raise ValidationError("You cannot change your own access")
    user = await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if user is None:
        raise NotFoundError("User not found")
    user.is_active = active
    if not active:
        await revoke_all_for_user(db, user.id)  # immediate logout everywhere
    await db.flush()
    await audit_service.record(
        db,
        "user.access_revoked" if not active else "user.access_restored",
        entity_type="user",
        entity_id=user.id,
    )
    return user


# ----------------------------------------------------- platform active-users view
ONLINE_WINDOW_MINUTES = 5  # last_seen within this window counts as "online"


@dataclass
class ActiveUserRow:
    user: User
    school: School | None
    signed_in: bool
    session_count: int
    last_login: datetime | None
    online: bool


async def list_active_users(
    db: AsyncSession,
    *,
    q: str | None = None,
    role: str | None = None,
    school_id: uuid.UUID | None = None,
    signed_in: bool | None = None,
    online_only: bool = False,
    is_active: bool | None = True,
    limit: int = 200,
) -> list[ActiveUserRow]:
    """Cross-school user directory (super admin). Includes per-user session state
    (currently signed in) and online status (last_seen within the window)."""
    now = datetime.now(UTC)
    online_cut = now - timedelta(minutes=ONLINE_WINDOW_MINUTES)

    sess = (
        select(
            Session.user_id.label("uid"),
            func.count().label("session_count"),
            func.max(Session.created_at).label("last_login"),
        )
        .where(Session.revoked.is_(False), Session.expires_at > now)
        .group_by(Session.user_id)
        .subquery()
    )

    stmt = (
        select(User, School, sess.c.session_count, sess.c.last_login)
        .outerjoin(School, User.school_id == School.id)
        .outerjoin(sess, sess.c.uid == User.id)
        .where(User.deleted_at.is_(None))
    )
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    if q and len(q.strip()) >= 2:
        pattern = f"%{q.lower().strip()}%"
        stmt = stmt.where(
            or_(func.lower(User.email).like(pattern), func.lower(User.full_name).like(pattern))
        )
    if role:
        stmt = stmt.join(Role, User.role_id == Role.id).where(Role.slug == role)
    if school_id is not None:
        stmt = stmt.where(User.school_id == school_id)
    if signed_in is True:
        stmt = stmt.where(sess.c.session_count.isnot(None))
    elif signed_in is False:
        stmt = stmt.where(sess.c.session_count.is_(None))
    if online_only:
        stmt = stmt.where(User.last_seen_at >= online_cut)

    stmt = stmt.order_by(nullslast(User.last_seen_at.desc())).limit(limit)
    rows = (await db.execute(stmt)).all()
    return [
        ActiveUserRow(
            user=user,
            school=school,
            signed_in=scount is not None,
            session_count=scount or 0,
            last_login=last_login,
            online=user.last_seen_at is not None and user.last_seen_at >= online_cut,
        )
        for user, school, scount, last_login in rows
    ]


async def active_users_summary(db: AsyncSession) -> dict:
    now = datetime.now(UTC)
    online_cut = now - timedelta(minutes=ONLINE_WINDOW_MINUTES)
    total_active = await db.scalar(
        select(func.count())
        .select_from(User)
        .where(User.deleted_at.is_(None), User.is_active.is_(True))
    )
    signed_in = await db.scalar(
        select(func.count(func.distinct(User.id)))
        .select_from(User)
        .join(Session, Session.user_id == User.id)
        .where(User.deleted_at.is_(None), Session.revoked.is_(False), Session.expires_at > now)
    )
    online = await db.scalar(
        select(func.count())
        .select_from(User)
        .where(
            User.deleted_at.is_(None),
            User.is_active.is_(True),
            User.last_seen_at >= online_cut,
        )
    )
    return {
        "total_active": int(total_active or 0),
        "signed_in": int(signed_in or 0),
        "online": int(online or 0),
    }
