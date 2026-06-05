"""Platform-wide active-users directory (super admin only).

Cross-tenant: shows every school's users with their session/online state, so a
super admin can see who is currently using the system. Tenant-independent.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_super_admin
from app.models.user import User
from app.schemas.user import (
    ActiveUserOut,
    ActiveUserSummary,
    UserAccessOut,
    UserAccessUpdate,
)
from app.services import user as user_service

router = APIRouter(
    prefix="/active-users",
    tags=["active-users"],
    dependencies=[Depends(require_super_admin)],
)


@router.get("/summary", response_model=ActiveUserSummary)
async def summary(db: DbSession) -> ActiveUserSummary:
    return ActiveUserSummary(**await user_service.active_users_summary(db))


@router.get("", response_model=list[ActiveUserOut])
async def list_active(
    db: DbSession,
    q: str | None = Query(None),
    role: str | None = Query(None),
    school_id: uuid.UUID | None = Query(None),
    signed_in: bool | None = Query(None),
    online_only: bool = Query(False),
    is_active: bool | None = Query(True),
    limit: int = Query(200, ge=1, le=500),
) -> list[ActiveUserOut]:
    rows = await user_service.list_active_users(
        db,
        q=q,
        role=role,
        school_id=school_id,
        signed_in=signed_in,
        online_only=online_only,
        is_active=is_active,
        limit=limit,
    )
    return [ActiveUserOut.from_row(r) for r in rows]


@router.patch("/{user_id}", response_model=UserAccessOut)
async def set_user_access(
    user_id: uuid.UUID,
    body: UserAccessUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_super_admin)],
) -> UserAccessOut:
    """Revoke (is_active=false) or restore a user's access, anywhere in the platform."""
    user = await user_service.set_user_active(
        db, user_id, active=body.is_active, actor_id=actor.id
    )
    return UserAccessOut(id=user.id, email=user.email, is_active=user.is_active)
