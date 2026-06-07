"""Public branding endpoint — no authentication required.

The frontend calls this at app boot to load the school's white-label
branding (logo, name, colors) before even showing the login page.
Tenant is resolved from the X-Tenant-Subdomain header.
"""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession
from app.core.config import settings
from app.core.db import get_db
from app.core.tenant import get_tenant
from app.models.school import School, SchoolStatus
from app.schemas.branding import BrandingOut

router = APIRouter(prefix="/branding", tags=["branding"])


@router.get("", response_model=BrandingOut)
async def get_branding(db: DbSession) -> BrandingOut:
    """Return branding for the school identified by the subdomain header.

    Falls back to platform defaults when no subdomain is present (super-admin).
    """
    school_id = get_tenant().school_id

    if school_id is None:
        # Platform root — return generic defaults
        return BrandingOut(
            name="BioAttend",
            subdomain="",
            logo_url=None,
            favicon_url=None,
            primary_color="#4f46e5",
            secondary_color="#818cf8",
            tagline="Attendance, automated.",
            support_email=None,
            keycloak_client_id=settings.KEYCLOAK_PLATFORM_CLIENT_ID,
        )

    # Bypass RLS for this public call — we only expose branding fields
    from sqlalchemy import text
    await db.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))

    school = await db.scalar(
        select(School).where(School.id == school_id, School.deleted_at.is_(None))
    )
    if school is None or school.status == SchoolStatus.suspended:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "School not found or suspended")

    return BrandingOut(
        name=school.name,
        subdomain=school.subdomain,
        logo_url=school.logo_url,
        favicon_url=school.favicon_url,
        primary_color=school.primary_color,
        secondary_color=school.secondary_color,
        tagline=school.tagline,
        support_email=school.support_email,
        keycloak_client_id=school.keycloak_client_id or school.subdomain,
    )
