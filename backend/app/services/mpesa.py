"""M-Pesa (Safaricom Daraja) STK-push behind a single interface.

The default ``mock`` provider simulates an STK push (returns a CheckoutRequestID,
no network) so the subscribe→pay→callback flow is fully testable. The real
Daraja adapter (``daraja``) does OAuth then an STK push; Daraja later POSTs the
result to ``MPESA_CALLBACK_URL`` (which must point at /api/v1/webhooks/mpesa).
Selected by ``settings.MPESA_PROVIDER`` — call sites don't change.
"""

import asyncio
import base64
import json
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime

from app.core.config import settings


@dataclass
class StkResult:
    ok: bool
    checkout_request_id: str | None = None
    error: str | None = None


def _daraja_host() -> str:
    return "sandbox.safaricom.co.ke" if settings.MPESA_SANDBOX else "api.safaricom.co.ke"


def _normalize_msisdn(phone: str) -> str:
    """Daraja wants 2547XXXXXXXX (digits only, no leading +)."""
    return phone.lstrip("+").strip()


def _oauth_token_sync() -> str:
    creds = base64.b64encode(
        f"{settings.MPESA_CONSUMER_KEY}:{settings.MPESA_CONSUMER_SECRET}".encode()
    ).decode()
    url = f"https://{_daraja_host()}/oauth/v1/generate?grant_type=client_credentials"
    req = urllib.request.Request(url)
    req.add_header("Authorization", f"Basic {creds}")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())["access_token"]


def _stk_push_sync(*, phone: str, amount_kes: int, account_ref: str) -> StkResult:
    try:
        token = _oauth_token_sync()
    except urllib.error.HTTPError as exc:
        return StkResult(ok=False, error=f"daraja oauth HTTP {exc.code}: {exc.read()[:200]!r}")
    except Exception as exc:
        return StkResult(ok=False, error=f"daraja oauth failed: {exc}")

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(
        f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}".encode()
    ).decode()
    msisdn = _normalize_msisdn(phone)
    body = {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": settings.MPESA_TRANSACTION_TYPE,
        "Amount": int(amount_kes),
        "PartyA": msisdn,
        "PartyB": settings.MPESA_SHORTCODE,
        "PhoneNumber": msisdn,
        "CallBackURL": settings.MPESA_CALLBACK_URL,
        "AccountReference": account_ref[:12],  # Daraja caps this at 12 chars
        "TransactionDesc": "BioAttend subscription",
    }
    url = f"https://{_daraja_host()}/mpesa/stkpush/v1/processrequest"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read() or "{}")
    except urllib.error.HTTPError as exc:
        return StkResult(ok=False, error=f"daraja stk HTTP {exc.code}: {exc.read()[:200]!r}")
    except Exception as exc:
        return StkResult(ok=False, error=f"daraja stk failed: {exc}")

    if str(payload.get("ResponseCode")) == "0":
        return StkResult(ok=True, checkout_request_id=payload.get("CheckoutRequestID"))
    return StkResult(
        ok=False,
        error=payload.get("ResponseDescription")
        or payload.get("errorMessage")
        or "STK push rejected",
    )


async def initiate_stk_push(*, phone: str, amount_kes: int, account_ref: str) -> StkResult:
    provider = settings.MPESA_PROVIDER
    if provider == "mock":
        return StkResult(ok=True, checkout_request_id=f"ws_CO_{uuid.uuid4().hex[:20]}")
    if provider == "daraja":
        return await asyncio.to_thread(
            _stk_push_sync, phone=phone, amount_kes=amount_kes, account_ref=account_ref
        )
    return StkResult(ok=False, error=f"unknown M-Pesa provider '{provider}'")
