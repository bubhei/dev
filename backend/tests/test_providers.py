"""Unit tests for the notification & payment provider adapters (no DB / no network).

The real HTTP/SMTP calls are monkeypatched, so these assert request construction
and response parsing for Africa's Talking (SMS), SMTP (email), and Daraja (M-Pesa).
"""

import json
import urllib.request

from app.core import security
from app.services import mpesa, providers


class _FakeResp:
    def __init__(self, body: str):
        self._b = body.encode()

    def read(self) -> bytes:
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


# ----------------------------------------------------------- security helpers
def test_generate_temp_password_is_random_and_policy_friendly():
    a = security.generate_temp_password()
    b = security.generate_temp_password()
    assert a != b
    assert a.endswith("!9")  # guaranteed symbol + digit
    assert len(a) >= 14


def test_reset_token_hash_roundtrip():
    token, token_hash = security.generate_reset_token()
    assert token and token_hash
    assert token != token_hash
    assert security.hash_token(token) == token_hash
    assert len(token_hash) == 64  # sha256 hex


# ----------------------------------------------------------- Africa's Talking SMS
async def test_sms_mock_provider(monkeypatch):
    monkeypatch.setattr(providers.settings, "NOTIFICATIONS_PROVIDER", "mock")
    r = await providers.send_sms("+254700000000", "hi")
    assert r.ok and r.provider_message_id.startswith("mock-")


async def test_sms_africastalking_success(monkeypatch):
    monkeypatch.setattr(providers.settings, "NOTIFICATIONS_PROVIDER", "africastalking")
    monkeypatch.setattr(providers.settings, "AFRICASTALKING_API_KEY", "k")
    monkeypatch.setattr(providers.settings, "AFRICASTALKING_USERNAME", "sandbox")
    monkeypatch.setattr(providers.settings, "AFRICASTALKING_SANDBOX", True)
    monkeypatch.setattr(providers.settings, "SMS_SENDER_ID", "BIOATTEND")

    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["apikey"] = req.get_header("Apikey")
        captured["body"] = req.data.decode()
        return _FakeResp(
            json.dumps(
                {"SMSMessageData": {"Recipients": [{"status": "Success", "messageId": "ATX1"}]}}
            )
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    r = await providers.send_sms("+254700000000", "hello")
    assert r.ok and r.provider_message_id == "ATX1"
    assert captured["url"] == "https://api.sandbox.africastalking.com/version1/messaging"
    assert captured["apikey"] == "k"
    assert "to=%2B254700000000" in captured["body"] and "from=BIOATTEND" in captured["body"]


async def test_sms_africastalking_rejected(monkeypatch):
    monkeypatch.setattr(providers.settings, "NOTIFICATIONS_PROVIDER", "africastalking")

    def fake_urlopen(req, timeout=None):
        return _FakeResp(
            json.dumps(
                {"SMSMessageData": {"Recipients": [{"status": "UserInBlacklist"}]}}
            )
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    r = await providers.send_sms("+254700000000", "x")
    assert not r.ok and r.error == "UserInBlacklist"


async def test_sms_africastalking_no_recipients(monkeypatch):
    monkeypatch.setattr(providers.settings, "NOTIFICATIONS_PROVIDER", "africastalking")

    def fake_urlopen(req, timeout=None):
        return _FakeResp(
            json.dumps({"SMSMessageData": {"Message": "InvalidSenderId", "Recipients": []}})
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    r = await providers.send_sms("+254700000000", "x")
    assert not r.ok and r.error == "InvalidSenderId"


# ----------------------------------------------------------- SMTP email
async def test_email_mock_provider(monkeypatch):
    monkeypatch.setattr(providers.settings, "EMAIL_PROVIDER", "mock")
    r = await providers.send_email("a@b.com", "Hi", "body")
    assert r.ok and r.provider_message_id.startswith("mock-")


async def test_email_smtp_sends_message(monkeypatch):
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            sent["host"] = host
            sent["port"] = port

        def starttls(self):
            sent["starttls"] = True

        def login(self, u, p):
            sent["login"] = (u, p)

        def send_message(self, msg):
            sent["to"] = msg["To"]
            sent["from"] = msg["From"]
            sent["subject"] = msg["Subject"]

        def quit(self):
            sent["quit"] = True

    monkeypatch.setattr(providers.settings, "EMAIL_PROVIDER", "smtp")
    monkeypatch.setattr(providers.settings, "SMTP_SSL", False)
    monkeypatch.setattr(providers.settings, "SMTP_STARTTLS", False)
    monkeypatch.setattr(providers.settings, "SMTP_USERNAME", "")
    monkeypatch.setattr(providers.settings, "SMTP_HOST", "mail.test")
    monkeypatch.setattr(providers.settings, "SMTP_PORT", 1025)
    monkeypatch.setattr(providers.settings, "EMAIL_FROM", "noreply@bioattend.io")
    monkeypatch.setattr(providers.smtplib, "SMTP", FakeSMTP)

    r = await providers.send_email("teacher@school.ac.ke", "Reset", "link")
    assert r.ok
    assert sent["host"] == "mail.test" and sent["port"] == 1025
    assert sent["to"] == "teacher@school.ac.ke"
    assert sent["from"] == "noreply@bioattend.io"
    assert sent["quit"] is True


async def test_email_smtp_failure_is_graceful(monkeypatch):
    def boom(host, port, timeout=None):
        raise OSError("connection refused")

    monkeypatch.setattr(providers.settings, "EMAIL_PROVIDER", "smtp")
    monkeypatch.setattr(providers.settings, "SMTP_SSL", False)
    monkeypatch.setattr(providers.smtplib, "SMTP", boom)
    r = await providers.send_email("a@b.com", "s", "t")
    assert not r.ok and "connection refused" in r.error


# ----------------------------------------------------------- M-Pesa Daraja
async def test_mpesa_mock_provider(monkeypatch):
    monkeypatch.setattr(mpesa.settings, "MPESA_PROVIDER", "mock")
    r = await mpesa.initiate_stk_push(phone="+254712345678", amount_kes=10, account_ref="x")
    assert r.ok and r.checkout_request_id.startswith("ws_CO_")


async def test_mpesa_daraja_stk_success(monkeypatch):
    monkeypatch.setattr(mpesa.settings, "MPESA_PROVIDER", "daraja")
    monkeypatch.setattr(mpesa.settings, "MPESA_SANDBOX", True)
    monkeypatch.setattr(mpesa.settings, "MPESA_CONSUMER_KEY", "ck")
    monkeypatch.setattr(mpesa.settings, "MPESA_CONSUMER_SECRET", "cs")
    monkeypatch.setattr(mpesa.settings, "MPESA_PASSKEY", "pk")
    monkeypatch.setattr(mpesa.settings, "MPESA_SHORTCODE", "174379")
    monkeypatch.setattr(
        mpesa.settings, "MPESA_CALLBACK_URL", "https://x.test/api/v1/webhooks/mpesa?token=t"
    )

    seen = {}

    def fake_urlopen(req, timeout=None):
        if "oauth" in req.full_url:
            assert req.get_header("Authorization").startswith("Basic ")
            return _FakeResp(json.dumps({"access_token": "TOK"}))
        assert req.get_header("Authorization") == "Bearer TOK"
        seen["body"] = json.loads(req.data.decode())
        return _FakeResp(json.dumps({"CheckoutRequestID": "ws_CO_1", "ResponseCode": "0"}))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    r = await mpesa.initiate_stk_push(
        phone="+254712345678", amount_kes=1500, account_ref="11111111-2222-3333"
    )
    assert r.ok and r.checkout_request_id == "ws_CO_1"
    b = seen["body"]
    assert b["PartyA"] == "254712345678"  # leading + stripped
    assert b["Amount"] == 1500
    assert len(b["AccountReference"]) <= 12  # Daraja cap
    assert b["CallBackURL"].endswith("token=t")


async def test_mpesa_daraja_stk_rejected(monkeypatch):
    monkeypatch.setattr(mpesa.settings, "MPESA_PROVIDER", "daraja")

    def fake_urlopen(req, timeout=None):
        if "oauth" in req.full_url:
            return _FakeResp(json.dumps({"access_token": "T"}))
        return _FakeResp(json.dumps({"ResponseCode": "1", "ResponseDescription": "Invalid Amount"}))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    r = await mpesa.initiate_stk_push(phone="+254712345678", amount_kes=0, account_ref="x")
    assert not r.ok and r.error == "Invalid Amount"


async def test_mpesa_daraja_oauth_failure_is_graceful(monkeypatch):
    monkeypatch.setattr(mpesa.settings, "MPESA_PROVIDER", "daraja")

    def boom(req, timeout=None):
        raise OSError("connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    r = await mpesa.initiate_stk_push(phone="+254712345678", amount_kes=10, account_ref="x")
    assert not r.ok and r.error.startswith("daraja oauth")
