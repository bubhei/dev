"""Super-admin client onboarding service.

Implements the 4-step wizard:
  Step 1 — create_school:        name + subdomain + timezone → school record + KC client
  Step 2 — complete_profile:     branding (logo, colors, contact info)
  Step 3 — assign_plan:          subscribe the school to a plan (delegates to billing)
  Step 4 — invite_first_admin:   create KC user + DB user, send invite email
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models.school import OnboardingStep, School
from app.models.user import User
from app.models.rbac import Role
from app.schemas.onboarding import (
    InviteAdminRequest,
    OnboardingProfileUpdate,
    SchoolOnboardCreate,
)
from app.services import keycloak_admin as kc
from app.services import rbac as rbac_service
from app.services import school as school_service


async def create_school(
    db: AsyncSession,
    data: SchoolOnboardCreate,
    by_user_id: uuid.UUID,
) -> School:
    """Step 1: create the school record + KC client."""
    school = await school_service.create_school(db, data)
    school.onboarded_by = by_user_id

    # Provision the KC client (non-blocking — we continue even if KC is slow)
    try:
        await kc.create_school_client(
            subdomain=school.subdomain,
            school_name=school.name,
            frontend_url=settings.FRONTEND_URL,
        )
        school.keycloak_client_id = school.subdomain
    except Exception:
        import logging
        logging.getLogger(__name__).warning(
            "KC client creation failed for '%s' — will retry at invite step",
            school.subdomain,
        )

    await db.flush()
    return school


async def complete_profile(
    db: AsyncSession,
    school_id: uuid.UUID,
    data: OnboardingProfileUpdate,
) -> School:
    """Step 2: update branding and contact info."""
    school = await _get_school(db, school_id)

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(school, field, value)

    if school.onboarding_step == OnboardingStep.created:
        school.onboarding_step = OnboardingStep.profile_complete

    await db.flush()
    return school


async def advance_to_subscribed(db: AsyncSession, school_id: uuid.UUID) -> School:
    """Step 3 callback: called by billing service after successful payment."""
    school = await _get_school(db, school_id)
    if school.onboarding_step in (OnboardingStep.created, OnboardingStep.profile_complete):
        school.onboarding_step = OnboardingStep.subscribed
    await db.flush()
    return school


async def invite_first_admin(
    db: AsyncSession,
    school_id: uuid.UUID,
    data: InviteAdminRequest,
) -> User:
    """Step 4: create KC user + DB user, send invite email."""
    school = await _get_school(db, school_id)

    # Ensure KC client exists
    if not school.keycloak_client_id:
        await kc.create_school_client(
            subdomain=school.subdomain,
            school_name=school.name,
            frontend_url=settings.FRONTEND_URL,
        )
        school.keycloak_client_id = school.subdomain

    # Check for email collision within this school
    existing = await db.scalar(
        select(User).where(
            User.school_id == school_id,
            User.email == data.email.lower(),
            User.deleted_at.is_(None),
        )
    )
    if existing:
        raise ConflictError(f"User '{data.email}' already exists in this school")

    # Resolve school_admin role
    role = await db.scalar(
        select(Role).where(Role.slug == "school_admin", Role.school_id.is_(None))
    )
    if role is None:
        raise NotFoundError("system role 'school_admin' not seeded")

    # Create in Keycloak
    kc_user_id = await kc.create_user(
        email=data.email,
        full_name=data.full_name,
        school_id=str(school_id),
        role_slug="school_admin",
    )
    await kc.assign_realm_role(kc_user_id, "school_admin")
    await kc.send_invite_email(
        kc_user_id=kc_user_id,
        client_id=school.subdomain,
        redirect_uri=f"{settings.FRONTEND_URL}/callback",
    )

    # Create in DB
    user = User(
        school_id=school_id,
        role_id=role.id,
        email=data.email.lower(),
        full_name=data.full_name,
        is_active=True,
        keycloak_id=kc_user_id,
    )
    db.add(user)

    # Advance onboarding
    if school.onboarding_step not in (
        OnboardingStep.devices_assigned,
        OnboardingStep.active,
    ):
        school.onboarding_step = OnboardingStep.subscribed
    school.onboarded_at = datetime.now(UTC)

    await db.flush()
    return user


async def _get_school(db: AsyncSession, school_id: uuid.UUID) -> School:
    school = await db.scalar(
        select(School).where(School.id == school_id, School.deleted_at.is_(None))
    )
    if school is None:
        raise NotFoundError(f"School {school_id} not found")
    return school
