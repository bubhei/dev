"""Tests for the Celery jobs' async cores: event processing, notification
dispatch, and subscription expiry. Run directly (no broker) against the DB."""

import uuid

import pytest

from app.worker import jobs
from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"
MONDAY = "2026-06-01"
PRESENT_TS = f"{MONDAY}T04:15:00Z"


async def _su_token(client, creds) -> str:
    return (await client.post(f"{API}/auth/login", json=creds)).json()["access_token"]


async def _setup_school_admin(client, su_token) -> tuple[str, str]:
    sub = f"job-{uuid.uuid4().hex[:8]}"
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


async def test_process_and_dispatch_jobs(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)

    session_id = (
        await client.post(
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
    ).json()["id"]
    sid = (
        await client.post(
            f"{API}/students", json={"admission_number": "J1", "full_name": "Job One"}, headers=h
        )
    ).json()["id"]
    gid = (
        await client.post(
            f"{API}/guardians",
            json={"name": "Mum", "phone": "0712345678", "preferred_method": "sms"},
            headers=h,
        )
    ).json()["id"]
    await client.post(
        f"{API}/students/{sid}/guardians", json={"guardian_id": gid, "is_primary": True}, headers=h
    )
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
                    "idempotency_key": "j-1",
                    "external_user_id": "J1",
                    "direction": "in",
                    "device_timestamp": PRESENT_TS,
                }
            ]
        },
        headers={"X-Device-Key": dev["api_key"]},
    )

    # the processing job turns the buffered event into an attendance log
    created = await jobs.process_all_events()
    assert created >= 1

    summary = (
        await client.get(
            f"{API}/attendance/summary?session_id={session_id}&date={MONDAY}", headers=h
        )
    ).json()
    assert summary["present"] == 1

    # a pending notification now exists; the dispatch job sends it
    pending = (await client.get(f"{API}/notifications?status=pending", headers=h)).json()
    assert pending["total"] >= 1

    sent = await jobs.dispatch_all()
    assert sent >= 1

    after = (await client.get(f"{API}/notifications?status=pending", headers=h)).json()
    assert after["total"] == 0  # this school's notifications were all dispatched


async def test_expire_subscriptions_job_runs(client, superadmin_creds):
    # No lapsed subscriptions are expected in the test data; the job should run
    # cleanly and return a count.
    expired = await jobs.expire_subscriptions()
    assert isinstance(expired, int)
    assert expired >= 0
