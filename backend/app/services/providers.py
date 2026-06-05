"""Notification delivery providers behind a single interface.

SMS provider is chosen by ``settings.NOTIFICATIONS_PROVIDER`` (mock |
africastalking); email by ``settings.EMAIL_PROVIDER`` (mock | smtp) — they are
independent, so you can run real email with mocked SMS. The ``mock`` providers
simulate delivery (no network) so the pipeline is testable without credentials.
Call sites only use ``send_sms`` / ``send_email`` and never change.
"""

import asyncio
import json
import smtplib
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import settings


@dataclass
class SendResult:
    ok: bool
    provider_message_id: str | None = None
    error: str | None = None


def _mock_id() -> str:
    return f"mock-{uuid.uuid4().hex}"


def _africastalking_url() -> str:
    host = (
        "api.sandbox.africastalking.com"
        if settings.AFRICASTALKING_SANDBOX
        else "api.africastalking.com"
    )
    return f"https://{host}/version1/messaging"


def _send_at_sms_sync(to: str, text: str) -> SendResult:
    """Blocking Africa's Talking SMS send; run via a thread off the event loop."""
    form = {
        "username": settings.AFRICASTALKING_USERNAME,
        "to": to,
        "message": text,
    }
    if settings.SMS_SENDER_ID:
        form["from"] = settings.SMS_SENDER_ID
    data = urllib.parse.urlencode(form).encode()
    req = urllib.request.Request(_africastalking_url(), data=data, method="POST")
    req.add_header("apiKey", settings.AFRICASTALKING_API_KEY)
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read() or "{}")
    except urllib.error.HTTPError as exc:
        return SendResult(ok=False, error=f"africastalking HTTP {exc.code}: {exc.read()[:200]!r}")
    except Exception as exc:  # network/timeout/parse
        return SendResult(ok=False, error=str(exc))

    recipients = payload.get("SMSMessageData", {}).get("Recipients", [])
    if not recipients:
        # No recipient accepted — surface AT's summary message (e.g. invalid sender).
        msg = payload.get("SMSMessageData", {}).get("Message", "no recipients accepted")
        return SendResult(ok=False, error=msg)
    r = recipients[0]
    # 100/101/102 are AT's "processed/sent/queued" success codes.
    if r.get("status") == "Success" or r.get("statusCode") in (100, 101, 102):
        return SendResult(ok=True, provider_message_id=r.get("messageId"))
    return SendResult(ok=False, error=r.get("status", "delivery failed"))


async def send_sms(to: str, text: str) -> SendResult:
    provider = settings.NOTIFICATIONS_PROVIDER
    if provider == "mock":
        return SendResult(ok=True, provider_message_id=_mock_id())
    if provider == "africastalking":
        return await asyncio.to_thread(_send_at_sms_sync, to, text)
    return SendResult(ok=False, error=f"unknown SMS provider '{provider}'")


def _send_smtp_sync(to: str, subject: str, text: str) -> None:
    """Blocking SMTP send; run via a thread so the event loop isn't blocked."""
    msg = EmailMessage()
    msg["From"] = settings.EMAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)

    if settings.SMTP_SSL:
        server: smtplib.SMTP = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15)
    else:
        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15)
    try:
        if settings.SMTP_STARTTLS and not settings.SMTP_SSL:
            server.starttls()
        if settings.SMTP_USERNAME:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(msg)
    finally:
        server.quit()


async def send_email(to: str, subject: str, text: str) -> SendResult:
    provider = settings.EMAIL_PROVIDER
    if provider == "mock":
        return SendResult(ok=True, provider_message_id=_mock_id())
    if provider == "smtp":
        try:
            await asyncio.to_thread(_send_smtp_sync, to, subject, text)
            return SendResult(ok=True, provider_message_id=f"smtp-{uuid.uuid4().hex}")
        except Exception as exc:  # surface delivery failure to the caller
            return SendResult(ok=False, error=str(exc))
    return SendResult(ok=False, error=f"unknown email provider '{provider}'")
