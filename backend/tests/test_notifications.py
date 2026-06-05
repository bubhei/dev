"""Integration tests for notifications: attendance triggers -> pending,
batch dispatch -> sent + SMS batch, delivery-receipt webhook, both-channel,
and the no-guardian no-op."""

import uuid

import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"
MONDAY = "2026-06-01"
PRESENT_TS = f"{MONDAY}T04:15:00Z"  # 07:15 local (Africa/Nairobi)


async def _su_token(client, creds) -> str:
    return (await client.post(f"{API}/auth/login", json=creds)).json()["access_token"]


async def _setup_school_admin(client, su_token) -> tuple[str, str]:
    sub = f"ntf-{uuid.uuid4().hex[:8]}"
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


async def _reporting_session(client, h) -> str:
    r = await client.post(
        f"{API}/attendance/sessions",
        json={
            "name": "Morning",
            "session_type": "reporting",
            "start_time": "07:00:00",
            "end_time": "08:00:00",
            "late_after": "07:30:00",
            "direction": "in",
            "active_weekdays": [0, 1, 2, 3, 4],
        },
        headers=h,
    )
    return r.json()["id"]


async def _student_with_guardian(client, h, adm, guardian_json) -> str:
    sid = (
        await client.post(
            f"{API}/students", json={"admission_number": adm, "full_name": adm}, headers=h
        )
    ).json()["id"]
    gid = (await client.post(f"{API}/guardians", json=guardian_json, headers=h)).json()["id"]
    await client.post(
        f"{API}/students/{sid}/guardians",
        json={"guardian_id": gid, "is_primary": True},
        headers=h,
    )
    return sid


async def _scan_and_process(client, h, adm, ts):
    dev = (
        await client.post(
            f"{API}/devices", json={"serial_number": f"ZK-{uuid.uuid4().hex[:6]}"}, headers=h
        )
    ).json()
    await client.post(
        f"{API}/gateway/events",
        json={
            "events": [
                {
                    "idempotency_key": f"k-{uuid.uuid4().hex[:8]}",
                    "external_user_id": adm,
                    "direction": "in",
                    "device_timestamp": ts,
                }
            ]
        },
        headers={"X-Device-Key": dev["api_key"]},
    )
    return (await client.post(f"{API}/attendance/process", headers=h)).json()


async def test_arrival_triggers_dispatch_and_delivery(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    await _reporting_session(client, h)
    await _student_with_guardian(
        client, h, "P1", {"name": "Mum", "phone": "0712345678", "preferred_method": "sms"}
    )

    await _scan_and_process(client, h, "P1", PRESENT_TS)

    # one pending SMS notification, trigger=arrival
    page = (await client.get(f"{API}/notifications?status=pending", headers=h)).json()
    assert page["total"] == 1
    n = page["items"][0]
    assert n["channel"] == "sms" and n["trigger"] == "arrival"
    assert "arrived" in n["message"]

    # dispatch -> sent + one SMS batch
    disp = (await client.post(f"{API}/notifications/dispatch", headers=h)).json()
    assert disp == {"sent": 1, "failed": 0, "sms_batches": 1}

    sent = (await client.get(f"{API}/notifications?status=sent", headers=h)).json()["items"]
    assert len(sent) == 1
    pmid = sent[0]["provider_message_id"]
    assert pmid

    # delivery receipt flips to delivered (wrong token rejected first)
    bad = await client.post(
        f"{API}/webhooks/notifications/dlr",
        json={"provider_message_id": pmid, "status": "Delivered"},
        headers={"X-Webhook-Token": "wrong"},
    )
    assert bad.status_code == 401

    ok = await client.post(
        f"{API}/webhooks/notifications/dlr",
        json={"provider_message_id": pmid, "status": "Delivered"},
        headers={"X-Webhook-Token": "change-me-dlr-token"},
    )
    assert ok.status_code == 200 and ok.json() == {"matched": True}

    delivered = (await client.get(f"{API}/notifications?status=delivered", headers=h)).json()
    assert delivered["total"] == 1


async def test_both_channels_create_two_notifications(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    await _reporting_session(client, h)
    await _student_with_guardian(
        client,
        h,
        "P2",
        {
            "name": "Dad",
            "phone": "0712000000",
            "email": "dad@example.org",
            "preferred_method": "both",
        },
    )
    await _scan_and_process(client, h, "P2", PRESENT_TS)

    page = (await client.get(f"{API}/notifications", headers=h)).json()
    channels = sorted(n["channel"] for n in page["items"])
    assert channels == ["email", "sms"]


async def test_absence_triggers_notification(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    session_id = await _reporting_session(client, h)
    await _student_with_guardian(
        client, h, "A1", {"name": "Mum", "phone": "0712345679", "preferred_method": "sms"}
    )

    sweep = (
        await client.post(
            f"{API}/attendance/sweep", json={"session_id": session_id, "date": MONDAY}, headers=h
        )
    ).json()
    assert sweep["marked_absent"] == 1

    page = (await client.get(f"{API}/notifications?status=pending", headers=h)).json()
    assert page["total"] == 1
    assert page["items"][0]["trigger"] == "absence"


async def test_no_guardian_no_notification(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    await _reporting_session(client, h)
    # student with no guardian linked
    await client.post(
        f"{API}/students", json={"admission_number": "NG1", "full_name": "No Guardian"}, headers=h
    )
    proc = await _scan_and_process(client, h, "NG1", PRESENT_TS)
    assert proc["logs_created"] == 1  # attendance still recorded

    page = (await client.get(f"{API}/notifications", headers=h)).json()
    assert page["total"] == 0  # but no notification without a reachable guardian


async def test_extra_guardian_notified_only_when_enabled(client, superadmin_creds):
    """Free/paid split: the primary guardian is always notified; an additional
    guardian is notified only after notify_enabled is set."""
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    await _reporting_session(client, h)

    def phone() -> str:
        return f"07{uuid.uuid4().int % 10**8:08d}"

    async def make(adm: str, enable_second: bool) -> str:
        sid = (
            await client.post(
                f"{API}/students", json={"admission_number": adm, "full_name": adm}, headers=h
            )
        ).json()["id"]
        g1 = (
            await client.post(
                f"{API}/guardians",
                json={"name": "Mum", "phone": phone(), "preferred_method": "sms"},
                headers=h,
            )
        ).json()["id"]
        g2 = (
            await client.post(
                f"{API}/guardians",
                json={"name": "Dad", "phone": phone(), "preferred_method": "sms"},
                headers=h,
            )
        ).json()["id"]
        await client.post(
            f"{API}/students/{sid}/guardians",
            json={"guardian_id": g1, "is_primary": True},
            headers=h,
        )
        r2 = await client.post(
            f"{API}/students/{sid}/guardians",
            json={"guardian_id": g2, "priority": 2},
            headers=h,
        )
        assert r2.json()["notify_enabled"] is False  # additional guardians start disabled
        if enable_second:
            pr = await client.patch(
                f"{API}/students/{sid}/guardians/{g2}",
                json={"notify_enabled": True},
                headers=h,
            )
            assert pr.status_code == 200 and pr.json()["notify_enabled"] is True
        return sid

    sid_free = await make("FREE1", enable_second=False)
    sid_paid = await make("PAID1", enable_second=True)

    await _scan_and_process(client, h, "FREE1", PRESENT_TS)
    await _scan_and_process(client, h, "PAID1", PRESENT_TS)

    free = (await client.get(f"{API}/notifications?student_id={sid_free}", headers=h)).json()
    paid = (await client.get(f"{API}/notifications?student_id={sid_paid}", headers=h)).json()
    assert free["total"] == 1  # primary only
    assert paid["total"] == 2  # primary + the enabled additional guardian


async def test_extra_guardian_paid_coverage_expiry(client, superadmin_creds):
    """Paid coverage gates by date: a future notify_until notifies; a past one does not."""
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    await _reporting_session(client, h)

    def phone() -> str:
        return f"07{uuid.uuid4().int % 10**8:08d}"

    async def make(adm: str, notify_until: str) -> str:
        sid = (
            await client.post(
                f"{API}/students", json={"admission_number": adm, "full_name": adm}, headers=h
            )
        ).json()["id"]
        g1 = (
            await client.post(
                f"{API}/guardians",
                json={"name": "Mum", "phone": phone(), "preferred_method": "sms"},
                headers=h,
            )
        ).json()["id"]
        g2 = (
            await client.post(
                f"{API}/guardians",
                json={"name": "Dad", "phone": phone(), "preferred_method": "sms"},
                headers=h,
            )
        ).json()["id"]
        await client.post(
            f"{API}/students/{sid}/guardians",
            json={"guardian_id": g1, "is_primary": True},
            headers=h,
        )
        await client.post(
            f"{API}/students/{sid}/guardians",
            json={"guardian_id": g2, "priority": 2},
            headers=h,
        )
        r = await client.patch(
            f"{API}/students/{sid}/guardians/{g2}",
            json={"notify_until": notify_until},
            headers=h,
        )
        assert r.status_code == 200 and r.json()["notify_until"] == notify_until
        return sid

    sid_active = await make("ACT1", "2999-12-31")  # far future -> active
    sid_expired = await make("EXP1", "2000-01-01")  # past -> lapsed

    await _scan_and_process(client, h, "ACT1", PRESENT_TS)
    await _scan_and_process(client, h, "EXP1", PRESENT_TS)

    active = (await client.get(f"{API}/notifications?student_id={sid_active}", headers=h)).json()
    expired = (await client.get(f"{API}/notifications?student_id={sid_expired}", headers=h)).json()
    assert active["total"] == 2  # primary + active paid guardian
    assert expired["total"] == 1  # primary only; paid coverage lapsed
