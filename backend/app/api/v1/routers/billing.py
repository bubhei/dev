"""Billing endpoints: plans (platform), subscriptions, payments."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, SchoolId, require_permission
from app.models.user import User
from app.schemas.billing import (
    PaymentOut,
    PlanCreate,
    PlanOut,
    SubscribeRequest,
    SubscribeResponse,
    SubscriptionOut,
)
from app.services import billing as billing_service

router = APIRouter(tags=["billing"])


# ------------------------------------------------------ plans (platform)
@router.post(
    "/plans",
    response_model=PlanOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("schools:manage"))],
)
async def create_plan(body: PlanCreate, db: DbSession) -> PlanOut:
    plan = await billing_service.create_plan(db, body.model_dump())
    return PlanOut.model_validate(plan)


@router.get(
    "/plans",
    response_model=list[PlanOut],
    dependencies=[Depends(require_permission("subscriptions:read"))],
)
async def list_plans(db: DbSession) -> list[PlanOut]:
    return [PlanOut.model_validate(p) for p in await billing_service.list_plans(db)]


# ------------------------------------------------------ subscriptions
@router.post(
    "/subscriptions", response_model=SubscribeResponse, status_code=status.HTTP_201_CREATED
)
async def subscribe(
    body: SubscribeRequest,
    db: DbSession,
    school_id: SchoolId,
    user: Annotated[User, Depends(require_permission("subscriptions:manage"))],
) -> SubscribeResponse:
    subscription, payment = await billing_service.subscribe(
        db, plan_id=body.plan_id, phone=body.phone, school_id=school_id, user_id=user.id
    )
    return SubscribeResponse(
        subscription=SubscriptionOut.model_validate(subscription),
        payment=PaymentOut.model_validate(payment),
    )


@router.get(
    "/subscriptions",
    response_model=list[SubscriptionOut],
    dependencies=[Depends(require_permission("subscriptions:read"))],
)
async def list_subscriptions(db: DbSession, school_id: SchoolId) -> list[SubscriptionOut]:
    return [SubscriptionOut.model_validate(s) for s in await billing_service.list_subscriptions(db)]


@router.get(
    "/subscriptions/current",
    response_model=SubscriptionOut | None,
    dependencies=[Depends(require_permission("subscriptions:read"))],
)
async def current_subscription(db: DbSession, school_id: SchoolId) -> SubscriptionOut | None:
    sub = await billing_service.current_subscription(db)
    return SubscriptionOut.model_validate(sub) if sub else None


# ------------------------------------------------------ payments
@router.get(
    "/payments",
    response_model=list[PaymentOut],
    dependencies=[Depends(require_permission("subscriptions:read"))],
)
async def list_payments(db: DbSession, school_id: SchoolId) -> list[PaymentOut]:
    return [PaymentOut.model_validate(p) for p in await billing_service.list_payments(db)]
