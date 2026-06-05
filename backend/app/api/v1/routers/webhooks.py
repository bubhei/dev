"""Inbound provider webhooks (e.g. SMS delivery receipts).

Authenticated by a shared secret header, not a user/JWT. Delivery receipts are
cross-tenant by nature (the provider knows nothing about schools), so the
handler elevates RLS to resolve the notification by its provider message id.
"""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, status
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.config import settings
from app.schemas.billing import MpesaCallback
from app.schemas.notification import DeliveryReceipt
from app.services import billing as billing_service
from app.services import notification as notification_service

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

_DELIVERED_STATES = {"delivered", "success", "delivrd"}


@router.post("/notifications/dlr")
async def sms_delivery_receipt(
    body: DeliveryReceipt,
    db: DbSession,
    x_webhook_token: Annotated[str | None, Header()] = None,
) -> dict[str, bool]:
    if not x_webhook_token or x_webhook_token != settings.NOTIFICATIONS_DLR_TOKEN:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid webhook token")

    # Elevate so the lookup by provider_message_id isn't hidden by tenant RLS.
    await db.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))
    matched = await notification_service.handle_delivery_receipt(
        db,
        provider_message_id=body.provider_message_id,
        delivered=body.status.strip().lower() in _DELIVERED_STATES,
    )
    return {"matched": matched}


@router.post("/mpesa")
async def mpesa_callback(
    body: MpesaCallback,
    db: DbSession,
    token: str | None = None,  # query param: Daraja cannot send custom headers
    x_webhook_token: Annotated[str | None, Header()] = None,
) -> dict[str, bool]:
    # Accept the shared secret from either the header (mock/tests) or the URL
    # query (real Daraja callbacks, which carry no custom headers).
    presented = x_webhook_token or token
    if not presented or presented != settings.MPESA_CALLBACK_TOKEN:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid webhook token")

    # Elevate so the payment lookup by CheckoutRequestID isn't hidden by RLS.
    await db.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))
    matched = await billing_service.handle_mpesa_callback(
        db,
        checkout_request_id=body.checkout_request_id,
        success=body.result_code == 0,
        mpesa_receipt=body.mpesa_receipt,
        reason=body.reason,
    )
    return {"matched": matched}
