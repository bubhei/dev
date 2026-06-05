"""Billing service: plans, subscribe (payment + STK push), callback activation.

subscribe() creates a pending subscription + pending payment and kicks off an
M-Pesa STK push; the asynchronous callback (handle_mpesa_callback) marks the
payment completed and activates the subscription. In production the expiry →
suspend transition runs as a scheduled job (PRD §3.11).
"""

import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.phone import InvalidPhoneError, normalize_msisdn
from app.models.guardian import Guardian, StudentGuardian
from app.models.payment import Payment, PaymentStatus
from app.models.plan import Plan
from app.models.school import School, SchoolStatus
from app.models.subscription import Subscription, SubscriptionStatus
from app.services import audit as audit_service
from app.services import mpesa

SUBSCRIPTION_DAYS = 365


# ----------------------------------------------------- plans (platform)
async def create_plan(db: AsyncSession, data: dict) -> Plan:
    plan = Plan(**data)
    db.add(plan)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(f"Plan code '{data.get('code')}' already exists") from exc
    return plan


async def list_plans(db: AsyncSession, *, active_only: bool = True) -> list[Plan]:
    query = select(Plan).where(Plan.deleted_at.is_(None))
    if active_only:
        query = query.where(Plan.is_active.is_(True))
    return list(await db.scalars(query.order_by(Plan.price_kes)))


async def get_plan(db: AsyncSession, plan_id: uuid.UUID) -> Plan:
    plan = await db.scalar(select(Plan).where(Plan.id == plan_id, Plan.deleted_at.is_(None)))
    if plan is None:
        raise NotFoundError("Plan not found")
    return plan


# ----------------------------------------------------- subscriptions / payments
async def subscribe(
    db: AsyncSession, *, plan_id: uuid.UUID, phone: str, school_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[Subscription, Payment]:
    plan = await get_plan(db, plan_id)
    try:
        msisdn = normalize_msisdn(phone)
    except InvalidPhoneError as exc:
        raise ValidationError(str(exc)) from exc

    subscription = Subscription(
        school_id=school_id, plan_id=plan.id, status=SubscriptionStatus.pending, created_by=user_id
    )
    db.add(subscription)
    await db.flush()

    payment = Payment(
        school_id=school_id,
        subscription_id=subscription.id,
        amount_kes=plan.price_kes,
        phone=msisdn,
        created_by=user_id,
    )
    db.add(payment)
    await db.flush()

    stk = await mpesa.initiate_stk_push(
        phone=msisdn, amount_kes=plan.price_kes, account_ref=str(subscription.id)
    )
    if stk.ok:
        payment.provider_ref = stk.checkout_request_id
    else:
        payment.status = PaymentStatus.failed
        payment.failure_reason = (stk.error or "STK push failed")[:255]

    await audit_service.record(
        db,
        "payment.initiate",
        entity_type="payment",
        entity_id=payment.id,
        details={"plan": plan.code, "amount_kes": plan.price_kes, "ok": stk.ok},
    )
    await db.flush()
    return subscription, payment


async def initiate_guardian_notify_payment(
    db: AsyncSession,
    *,
    student_id: uuid.UUID,
    guardian_id: uuid.UUID,
    school_id: uuid.UUID,
    user_id: uuid.UUID | None,
) -> Payment:
    """Start an M-Pesa STK push to a parent to enable notifications for an
    additional (non-primary) guardian. The callback flips ``notify_enabled``."""
    link = await db.scalar(
        select(StudentGuardian).where(
            StudentGuardian.student_id == student_id,
            StudentGuardian.guardian_id == guardian_id,
        )
    )
    if link is None:
        raise NotFoundError("Guardian is not linked to this student")
    if link.is_primary:
        raise ValidationError("The primary guardian is notified for free")
    if link.notify_active(date.today()):
        # Already covered (comped, or paid and not yet expired) — pay again only
        # once it has lapsed.
        raise ConflictError("Notifications are already active for this guardian")

    guardian = await db.scalar(
        select(Guardian).where(Guardian.id == guardian_id, Guardian.deleted_at.is_(None))
    )
    if guardian is None or not guardian.phone:
        raise ValidationError("Guardian has no phone number to charge")

    fee = settings.GUARDIAN_NOTIFY_FEE_KES
    payment = Payment(
        school_id=school_id,
        student_guardian_id=link.id,
        amount_kes=fee,
        phone=guardian.phone,
        created_by=user_id,
    )
    db.add(payment)
    await db.flush()

    stk = await mpesa.initiate_stk_push(
        phone=guardian.phone, amount_kes=fee, account_ref=f"ALERTS-{str(link.id)[:6]}"
    )
    if stk.ok:
        payment.provider_ref = stk.checkout_request_id
    else:
        payment.status = PaymentStatus.failed
        payment.failure_reason = (stk.error or "STK push failed")[:255]

    await audit_service.record(
        db,
        "payment.guardian_notify.initiate",
        entity_type="payment",
        entity_id=payment.id,
        details={"guardian_id": str(guardian_id), "amount_kes": fee, "ok": stk.ok},
    )
    await db.flush()
    return payment


async def handle_mpesa_callback(
    db: AsyncSession,
    *,
    checkout_request_id: str,
    success: bool,
    mpesa_receipt: str | None = None,
    reason: str | None = None,
) -> bool:
    """Apply an M-Pesa result. Cross-tenant by nature (no subdomain); the caller
    elevates RLS first. Idempotent. Returns True if a payment matched."""
    payment = await db.scalar(select(Payment).where(Payment.provider_ref == checkout_request_id))
    if payment is None:
        return False
    if payment.status == PaymentStatus.completed:
        return True  # idempotent: already applied

    if not success:
        payment.status = PaymentStatus.failed
        payment.failure_reason = (reason or "payment failed")[:255]
        await db.flush()
        return True

    payment.status = PaymentStatus.completed
    payment.mpesa_receipt = mpesa_receipt
    # Apply whatever the payment was for.
    if payment.subscription_id is not None:
        await _activate_subscription(db, payment.subscription_id, payment.school_id)
    if payment.student_guardian_id is not None:
        await _enable_guardian_notify(db, payment.student_guardian_id)
    await db.flush()
    return True


async def _enable_guardian_notify(db: AsyncSession, link_id: uuid.UUID) -> None:
    link = await db.get(StudentGuardian, link_id)
    if link is None:
        return
    # Renew from the later of today or the current expiry (so paying early extends).
    base = max(date.today(), link.notify_until) if link.notify_until else date.today()
    link.notify_until = base + timedelta(days=settings.GUARDIAN_NOTIFY_PERIOD_DAYS)


async def _activate_subscription(
    db: AsyncSession, subscription_id: uuid.UUID | None, school_id: uuid.UUID
) -> None:
    if subscription_id is None:
        return
    sub = await db.scalar(select(Subscription).where(Subscription.id == subscription_id))
    if sub is None:
        return
    # Expire any other currently-active subscription for the school.
    others = await db.scalars(
        select(Subscription).where(
            Subscription.school_id == school_id,
            Subscription.id != sub.id,
            Subscription.status == SubscriptionStatus.active,
        )
    )
    for o in others:
        o.status = SubscriptionStatus.expired

    today = date.today()
    sub.status = SubscriptionStatus.active
    sub.start_date = today
    sub.end_date = today + timedelta(days=SUBSCRIPTION_DAYS)

    # Re-activate the school if it had been suspended for non-payment.
    school = await db.get(School, school_id)
    if school is not None and school.status == SchoolStatus.suspended:
        school.status = SchoolStatus.active


async def list_subscriptions(db: AsyncSession) -> list[Subscription]:
    return list(await db.scalars(select(Subscription).order_by(Subscription.created_at.desc())))


async def current_subscription(db: AsyncSession) -> Subscription | None:
    return await db.scalar(
        select(Subscription)
        .where(Subscription.status == SubscriptionStatus.active)
        .order_by(Subscription.end_date.desc())
        .limit(1)
    )


async def list_payments(db: AsyncSession) -> list[Payment]:
    return list(await db.scalars(select(Payment).order_by(Payment.created_at.desc())))
