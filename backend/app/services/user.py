"""User management service (admin-facing). All access is RLS-scoped per school."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, nullslast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.rbac import Role
from app.models.school import School
from app.models.session import Session
from app.models.user import SUPER_ADMIN_SLUG, User
from app.schemas.user import UserCreate, UserUpdate
from app.services import audit as audit_service
from app.services import keycloak_admin as kc

# Access token lifetime proxy for "online/signed-in" detection
_ACCESS_TOKEN_LIFETIME_MINUTES = 15
_SESSION_HISTORY_DAYS = 30
ONLINE_WINDOW_MINUTES = 5


async def _resolve_role(db: AsyncSession, slug: str, school_id: uuid.UUID) -> Role | None:
    return await db.scalar(
        select(Role)
        .where(Role.slug == slug, or_(Role.school_id == school_id, Role.school_id.is_(None)))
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

    # Create the Keycloak user; get back the KC sub (user ID)
    kc_user_id: str | None = None
    try:
        from sqlalchemy import select as _sel
        school = await db.scalar(
            _sel(School).where(School.id == school_id, School.deleted_at.is_(None))
        )
        kc_user_id = await kc.create_user(
            email=email,
            full_name=data.full_name,
            school_id=str(school_id),
            role_slug=data.role_slug,
        )
        await kc.assign_realm_role(kc_user_id, data.role_slug)
        if school:
            from app.core.config import settings
            await kc.send_invite_email(
                kc_user_id=kc_user_id,
                client_id=school.subdomain,
                redirect_uri=f"{settings.FRONTEND_URL}/callback",
            )
    except Exception:
        import logging
        logging.getLogger(__name__).warning(
            "KC user creation failed for '%s' — DB user created without keycloak_id",
            email,
        )

    user = User(
        school_id=school_id,
        email=email,
        full_name=data.full_name,
        keycloak_id=kc_user_id,
    )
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
    if user_id == actor_id:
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
        user.role = role

    if "is_active" in fields and fields["is_active"] is not None:
        user.is_active = fields["is_active"]
        # Mirror activation state in Keycloak
        if user.keycloak_id:
            try:
                if not user.is_active:
                    await kc.disable_user(user.keycloak_id)
                else:
                    await kc.enable_user(user.keycloak_id)
            except Exception:
                import logging
                logging.getLogger(__name__).warning(
                    "Failed to sync active state for KC user %s", user.keycloak_id
                )

    await db.flush()
    await audit_service.record(
        db, "user.update", entity_type="user", entity_id=user.id, details=fields
    )
    return user


async def reset_password(
    db: AsyncSession, user_id: uuid.UUID, *, school_id: uuid.UUID
) -> tuple[User, str]:
    """Admin action: trigger a KC password-reset email for the user.

    Returns the user and a message (no plaintext password — KC handles it).
    """
    user = await db.scalar(
        select(User).where(
            User.id == user_id, User.school_id == school_id, User.deleted_at.is_(None)
        )
    )
    if user is None:
        raise NotFoundError("User not found")

    school = await db.scalar(
        select(School).where(School.id == school_id, School.deleted_at.is_(None))
    )

    if user.keycloak_id and school:
        from app.core.config import settings
        await kc.send_invite_email(
            kc_user_id=user.keycloak_id,
            client_id=school.subdomain,
            redirect_uri=f"{settings.FRONTEND_URL}/callback",
        )

    await db.flush()
    await audit_service.record(
        db, "user.reset_password", entity_type="user", entity_id=user.id
    )
    return user, "Password reset email sent via Keycloak"


async def search_users_global(
    db: AsyncSession,
    *,
    q: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    limit: int = 20,
) -> list[tuple[User, School | None]]:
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
    result = await db.scalars(
        select(User)
        .where(User.school_id == school_id, User.deleted_at.is_(None))
        .order_by(User.email)
    )
    return list(result)


async def set_user_active(
    db: AsyncSession, user_id: uuid.UUID, *, active: bool, actor_id: uuid.UUID
) -> User:
    if user_id == actor_id:
        raise ValidationError("You cannot change your own access")
    user = await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if user is None:
        raise NotFoundError("User not found")
    user.is_active = active
    if user.keycloak_id:
        try:
            if not active:
                await kc.disable_user(user.keycloak_id)
            else:
                await kc.enable_user(user.keycloak_id)
        except Exception:
            import logging
            logging.getLogger(__name__).warning(
                "Failed to sync KC active state for user %s", user.keycloak_id
            )
    await db.flush()
    await audit_service.record(
        db,
        "user.access_revoked" if not active else "user.access_restored",
        entity_type="user",
        entity_id=user.id,
    )
    return user


# ----------------------------------------------------- platform active-users view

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
    now = datetime.now(UTC)
    online_cut = now - timedelta(minutes=ONLINE_WINDOW_MINUTES)
    history_cut = now - timedelta(days=_SESSION_HISTORY_DAYS)

    # Session subquery — count login events in the last 30 days (audit trail)
    sess = (
        select(
            Session.user_id.label("uid"),
            func.count().label("session_count"),
            func.max(Session.created_at).label("last_login"),
        )
        .where(Session.created_at > history_cut)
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

    # "signed_in" = last_seen within access token lifetime (~15 min)
    recently = now - timedelta(minutes=_ACCESS_TOKEN_LIFETIME_MINUTES)
    if signed_in is True:
        stmt = stmt.where(User.last_seen_at >= recently)
    elif signed_in is False:
        stmt = stmt.where(
            or_(User.last_seen_at.is_(None), User.last_seen_at < recently)
        )
    if online_only:
        stmt = stmt.where(User.last_seen_at >= online_cut)

    stmt = stmt.order_by(nullslast(User.last_seen_at.desc())).limit(limit)
    rows = (await db.execute(stmt)).all()

    recently_ts = now - timedelta(minutes=_ACCESS_TOKEN_LIFETIME_MINUTES)
    return [
        ActiveUserRow(
            user=user,
            school=school,
            signed_in=user.last_seen_at is not None and user.last_seen_at >= recently_ts,
            session_count=scount or 0,
            last_login=last_login,
            online=user.last_seen_at is not None and user.last_seen_at >= online_cut,
        )
        for user, school, scount, last_login in rows
    ]


async def active_users_summary(db: AsyncSession) -> dict:
    now = datetime.now(UTC)
    online_cut = now - timedelta(minutes=ONLINE_WINDOW_MINUTES)
    recently = now - timedelta(minutes=_ACCESS_TOKEN_LIFETIME_MINUTES)

    total_active = await db.scalar(
        select(func.count())
        .select_from(User)
        .where(User.deleted_at.is_(None), User.is_active.is_(True))
    )
    signed_in = await db.scalar(
        select(func.count())
        .select_from(User)
        .where(
            User.deleted_at.is_(None),
            User.last_seen_at >= recently,
        )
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
