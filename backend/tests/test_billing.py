"""Integration tests for billing: plan creation (platform), subscribe + STK push,
M-Pesa callback (success activates subscription / failure), and tenant isolation."""

import uuid

import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"
MPESA_TOKEN = "change-me-mpesa-token"


async def _su_token(client, creds) -> str:
    return (await client.post(f"{API}/auth/login", json=creds)).json()["access_token"]


async def _setup_school_admin(client, su_token) -> tuple[str, str]:
    sub = f"bil-{uuid.uuid4().hex[:8]}"
    su_auth = {"Authorization": f"Bearer {su_token}"}
    await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=su_auth)
    email = f"admin-{sub}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": email, "password": "Password123!", "role_slug": "school_admin"},
        headers={**su_auth, "X-Tenant-Subdomain": sub},
    )
    r = await client.post(
        f"{API}/auth/login",
        json={"email": email, "password": "Password123!"},
        headers={"X-Tenant-Subdomain": sub},
    )
    return r.json()["access_token"], sub


def _h(token: str, sub: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Tenant-Subdomain": sub}


async def _create_plan(client, su_token) -> dict:
    r = await client.post(
        f"{API}/plans",
        json={
            "code": f"basic-{uuid.uuid4().hex[:6]}",
            "name": "Basic Yearly",
            "price_kes": 30000,
            "student_limit": 500,
            "device_limit": 5,
            "sms_quota": 10000,
        },
        headers={"Authorization": f"Bearer {su_token}"},
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_only_super_admin_creates_plans(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    await _create_plan(client, su)  # super admin OK

    tok, sub = await _setup_school_admin(client, su)
    r = await client.post(
        f"{API}/plans",
        json={"code": "x", "name": "X", "price_kes": 1},
        headers=_h(tok, sub),
    )
    assert r.status_code == 403  # school admin lacks schools:manage


async def test_subscribe_then_callback_activates(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    plan = await _create_plan(client, su)
    tok, sub = await _setup_school_admin(client, su)
    h = _h(tok, sub)

    # plans are visible to the school admin
    plans = (await client.get(f"{API}/plans", headers=h)).json()
    assert any(p["id"] == plan["id"] for p in plans)

    # subscribe -> pending subscription + pending payment + STK push ref
    resp = await client.post(
        f"{API}/subscriptions",
        json={"plan_id": plan["id"], "phone": "0712345678"},
        headers=h,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["subscription"]["status"] == "pending"
    assert body["payment"]["status"] == "pending"
    assert body["payment"]["amount_kes"] == 30000
    checkout_id = body["payment"]["provider_ref"]
    assert checkout_id

    # no active subscription yet
    assert (await client.get(f"{API}/subscriptions/current", headers=h)).json() is None

    # M-Pesa success callback (wrong token rejected first)
    bad = await client.post(
        f"{API}/webhooks/mpesa",
        json={"checkout_request_id": checkout_id, "result_code": 0},
        headers={"X-Webhook-Token": "nope"},
    )
    assert bad.status_code == 401

    ok = await client.post(
        f"{API}/webhooks/mpesa",
        json={"checkout_request_id": checkout_id, "result_code": 0, "mpesa_receipt": "QABC123"},
        headers={"X-Webhook-Token": MPESA_TOKEN},
    )
    assert ok.status_code == 200 and ok.json() == {"matched": True}

    # subscription is now active with dates
    current = (await client.get(f"{API}/subscriptions/current", headers=h)).json()
    assert current is not None
    assert current["status"] == "active"
    assert current["start_date"] and current["end_date"]

    # payment completed with receipt
    payments = (await client.get(f"{API}/payments", headers=h)).json()
    assert payments[0]["status"] == "completed"
    assert payments[0]["mpesa_receipt"] == "QABC123"

    # idempotent: replaying the callback keeps it matched
    again = await client.post(
        f"{API}/webhooks/mpesa",
        json={"checkout_request_id": checkout_id, "result_code": 0},
        headers={"X-Webhook-Token": MPESA_TOKEN},
    )
    assert again.json() == {"matched": True}


async def test_failed_payment_leaves_subscription_pending(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    plan = await _create_plan(client, su)
    tok, sub = await _setup_school_admin(client, su)
    h = _h(tok, sub)

    body = (
        await client.post(
            f"{API}/subscriptions",
            json={"plan_id": plan["id"], "phone": "0712345678"},
            headers=h,
        )
    ).json()
    checkout_id = body["payment"]["provider_ref"]

    fail = await client.post(
        f"{API}/webhooks/mpesa",
        json={
            "checkout_request_id": checkout_id,
            "result_code": 1032,
            "reason": "Cancelled by user",
        },
        headers={"X-Webhook-Token": MPESA_TOKEN},
    )
    assert fail.json() == {"matched": True}

    assert (await client.get(f"{API}/subscriptions/current", headers=h)).json() is None
    payments = (await client.get(f"{API}/payments", headers=h)).json()
    assert payments[0]["status"] == "failed"


async def test_invalid_phone_rejected(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    plan = await _create_plan(client, su)
    tok, sub = await _setup_school_admin(client, su)
    r = await client.post(
        f"{API}/subscriptions",
        json={"plan_id": plan["id"], "phone": "12345"},
        headers=_h(tok, sub),
    )
    assert r.status_code == 422


async def test_billing_tenant_isolation(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    plan = await _create_plan(client, su)
    tok_a, sub_a = await _setup_school_admin(client, su)
    tok_b, sub_b = await _setup_school_admin(client, su)

    await client.post(
        f"{API}/subscriptions",
        json={"plan_id": plan["id"], "phone": "0712345678"},
        headers=_h(tok_a, sub_a),
    )

    a_subs = (await client.get(f"{API}/subscriptions", headers=_h(tok_a, sub_a))).json()
    b_subs = (await client.get(f"{API}/subscriptions", headers=_h(tok_b, sub_b))).json()
    assert len(a_subs) == 1
    assert len(b_subs) == 0  # school B sees none of school A's subscriptions


async def test_parent_pays_to_enable_extra_guardian_notifications(client, superadmin_creds):
    """A parent's M-Pesa payment flips notify_enabled for an extra guardian."""
    su = await _su_token(client, superadmin_creds)
    token, sub = await _setup_school_admin(client, su)
    h = _h(token, sub)

    sid = (
        await client.post(
            f"{API}/students", json={"admission_number": "S1", "full_name": "S1"}, headers=h
        )
    ).json()["id"]
    g_primary = (
        await client.post(
            f"{API}/guardians",
            json={"name": "Mum", "phone": "0712345678", "preferred_method": "sms"},
            headers=h,
        )
    ).json()["id"]
    g_extra = (
        await client.post(
            f"{API}/guardians",
            json={"name": "Dad", "phone": "0722333444", "preferred_method": "sms"},
            headers=h,
        )
    ).json()["id"]
    await client.post(
        f"{API}/students/{sid}/guardians",
        json={"guardian_id": g_primary, "is_primary": True},
        headers=h,
    )
    await client.post(
        f"{API}/students/{sid}/guardians",
        json={"guardian_id": g_extra, "priority": 2},
        headers=h,
    )

    # Primary is free -> cannot be charged.
    pr = await client.post(
        f"{API}/students/{sid}/guardians/{g_primary}/request-notify-payment", headers=h
    )
    assert pr.status_code == 422, pr.text

    # Request payment for the extra guardian -> STK push (mock) accepted.
    pr = await client.post(
        f"{API}/students/{sid}/guardians/{g_extra}/request-notify-payment", headers=h
    )
    assert pr.status_code == 201, pr.text
    checkout_id = pr.json()["checkout_request_id"]
    assert checkout_id and pr.json()["amount_kes"] >= 0

    # Still disabled until the callback confirms payment.
    links = (await client.get(f"{API}/students/{sid}/guardians", headers=h)).json()
    extra = next(link for link in links if link["guardian_id"] == g_extra)
    assert extra["notify_enabled"] is False

    # M-Pesa success callback -> notify_enabled flips on.
    ok = await client.post(
        f"{API}/webhooks/mpesa",
        json={"checkout_request_id": checkout_id, "result_code": 0, "mpesa_receipt": "QXY1"},
        headers={"X-Webhook-Token": MPESA_TOKEN},
    )
    assert ok.status_code == 200 and ok.json() == {"matched": True}

    links = (await client.get(f"{API}/students/{sid}/guardians", headers=h)).json()
    extra = next(link for link in links if link["guardian_id"] == g_extra)
    assert extra["notify_until"] is not None  # paid coverage now set (with an expiry)

    # Already active -> a second payment request is rejected.
    dup = await client.post(
        f"{API}/students/{sid}/guardians/{g_extra}/request-notify-payment", headers=h
    )
    assert dup.status_code == 409, dup.text
