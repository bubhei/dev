"""User management within a school. Requests must carry a tenant (subdomain)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import DbSession, require_permission
from app.core.tenant import get_tenant
from app.models.user import User
from app.schemas.auth import UserOut
from app.schemas.user import PasswordResetResult, UserCreate, UserUpdate
from app.services import user as user_service

router = APIRouter(prefix="/users", tags=["users"])


def _require_tenant():
    school_id = get_tenant().school_id
    if school_id is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "This endpoint requires a school context (use the school subdomain).",
        )
    return school_id


@router.post(
    "",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("users:manage"))],
)
async def create_user(body: UserCreate, db: DbSession) -> UserOut:
    school_id = _require_tenant()
    user = await user_service.create_user(db, body, school_id=school_id)
    return UserOut.from_user(user)


@router.get(
    "",
    response_model=list[UserOut],
    dependencies=[Depends(require_permission("users:read"))],
)
async def list_users(db: DbSession) -> list[UserOut]:
    school_id = _require_tenant()
    users = await user_service.list_users(db, school_id=school_id)
    return [UserOut.from_user(u) for u in users]


@router.patch(
    "/{user_id}",
    response_model=UserOut,
)
async def update_user(
    user_id: uuid.UUID,
    body: UserUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_permission("users:manage"))],
) -> UserOut:
    school_id = _require_tenant()
    user = await user_service.update_user(
        db, user_id, body, school_id=school_id, actor_id=actor.id
    )
    return UserOut.from_user(user)


@router.post(
    "/{user_id}/reset-password",
    response_model=PasswordResetResult,
    dependencies=[Depends(require_permission("users:manage"))],
)
async def reset_password(user_id: uuid.UUID, db: DbSession) -> PasswordResetResult:
    school_id = _require_tenant()
    user, temp_password = await user_service.reset_password(db, user_id, school_id=school_id)
    return PasswordResetResult(
        user_id=user.id, email=user.email, temporary_password=temp_password
    )
