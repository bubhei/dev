"""Super-admin client onboarding wizard endpoints.

4-step wizard that a super admin uses to onboard a new school (client):
  POST /onboarding/schools              Step 1 — create school + KC client
  PUT  /onboarding/schools/{id}/profile Step 2 — branding upload
  POST /onboarding/schools/{id}/invite  Step 4 — invite first School Admin

Step 3 (subscription/plan) is handled via the existing /subscriptions endpoint;
the billing service calls onboarding_service.advance_to_subscribed() on payment.
"""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, require_super_admin
from app.schemas.onboarding import (
    InviteAdminRequest,
    OnboardingAdminOut,
    OnboardingProfileUpdate,
    OnboardingSchoolOut,
    SchoolOnboardCreate,
)
from app.services import onboarding as onboarding_service

router = APIRouter(
    prefix="/onboarding",
    tags=["onboarding"],
    dependencies=[Depends(require_super_admin)],
)


@router.post(
    "/schools",
    response_model=OnboardingSchoolOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_school(
    body: SchoolOnboardCreate,
    db: DbSession,
    super_admin=Depends(require_super_admin),
) -> OnboardingSchoolOut:
    """Step 1: create school record and provision its Keycloak client."""
    school = await onboarding_service.create_school(db, body, by_user_id=super_admin.id)
    return OnboardingSchoolOut.model_validate(school)


@router.put("/schools/{school_id}/profile", response_model=OnboardingSchoolOut)
async def update_profile(
    school_id: uuid.UUID,
    body: OnboardingProfileUpdate,
    db: DbSession,
) -> OnboardingSchoolOut:
    """Step 2: set branding (logo, colors, contact info)."""
    school = await onboarding_service.complete_profile(db, school_id, body)
    return OnboardingSchoolOut.model_validate(school)


@router.post(
    "/schools/{school_id}/invite",
    response_model=OnboardingAdminOut,
    status_code=status.HTTP_201_CREATED,
)
async def invite_admin(
    school_id: uuid.UUID,
    body: InviteAdminRequest,
    db: DbSession,
) -> OnboardingAdminOut:
    """Step 4: create the first School Admin in KC + DB and send an invite email."""
    user = await onboarding_service.invite_first_admin(db, school_id, body)
    return OnboardingAdminOut.model_validate(user)
