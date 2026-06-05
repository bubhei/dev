"""School (tenant) management — platform/super-admin scope."""

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, require_permission
from app.schemas.school import SchoolCreate, SchoolOut
from app.schemas.user import SchoolBrief, UserSearchResult
from app.services import school as school_service
from app.services import user as user_service

router = APIRouter(prefix="/schools", tags=["schools"])


@router.post(
    "",
    response_model=SchoolOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("schools:manage"))],
)
async def create_school(body: SchoolCreate, db: DbSession) -> SchoolOut:
    school = await school_service.create_school(db, body)
    return SchoolOut.model_validate(school)


@router.get(
    "",
    response_model=list[SchoolOut],
    dependencies=[Depends(require_permission("schools:manage"))],
)
async def list_schools(db: DbSession) -> list[SchoolOut]:
    schools = await school_service.list_schools(db)
    return [SchoolOut.model_validate(s) for s in schools]


@router.get(
    "/user-search",
    response_model=list[UserSearchResult],
    dependencies=[Depends(require_permission("schools:manage"))],
)
async def search_users(
    db: DbSession,
    q: str | None = Query(None, description="Email or name fragment (min 2 chars)"),
    role: str | None = Query(None, description="Filter by role slug, e.g. 'teacher'"),
    is_active: bool | None = Query(None, description="Filter by active status"),
    limit: int = Query(20, ge=1, le=100),
) -> list[UserSearchResult]:
    """Platform-wide user lookup: find a user and which school they belong to.

    At least one of q (>= 2 chars), role, or is_active must be supplied.
    """
    rows = await user_service.search_users_global(
        db, q=q, role=role, is_active=is_active, limit=limit
    )
    return [
        UserSearchResult(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role.slug,
            is_active=u.is_active,
            school=SchoolBrief(id=s.id, name=s.name, subdomain=s.subdomain) if s else None,
        )
        for u, s in rows
    ]
