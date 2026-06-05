"""Integration tests for the attendance engine: event processing (present/late),
absence sweep, manual override, duplicate-scan prevention, non-school-day guard.

Times are interpreted in the school timezone (Africa/Nairobi, UTC+3). The fixed
date 2026-06-01 is a Monday; 2026-06-07 is a Sunday.
"""

import uuid

import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"
MONDAY = "2026-06-01"
SUNDAY = "2026-06-07"


async def _su_token(client, creds) -> str:
    return (await client.post(f"{API}/auth/login", json=creds)).json()["access_token"]


async def _setup_school_admin(client, su_token) -> tuple[str, str]:
    sub = f"att-{uuid.uuid4().hex[:8]}"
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


async def _student(client, h, adm: str) -> str:
    r = await client.post(
        f"{API}/students", json={"admission_number": adm, "full_name": adm}, headers=h
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _summary(client, h, session_id, day):
    r = await client.get(f"{API}/attendance/summary?session_id={session_id}&date={day}", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


async def test_attendance_full_pipeline(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)

    # reporting session 07:00-08:00, late after 07:30, Mon-Fri, expects "in" scans
    session = (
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
    ).json()
    sid = session["id"]

    await _student(client, h, "P1")  # will be present
    await _student(client, h, "L1")  # will be late
    adm_absent = await _student(client, h, "A1")  # never scans -> absent

    # register a device and push scans (UTC times -> +3 local)
    dev = (
        await client.post(
            f"{API}/devices", json={"serial_number": f"ZK-{uuid.uuid4().hex[:6]}"}, headers=h
        )
    ).json()
    key_headers = {"X-Device-Key": dev["api_key"]}
    batch = {
        "events": [
            {  # local 07:15 -> present
                "idempotency_key": "p-1",
                "external_user_id": "P1",
                "direction": "in",
                "device_timestamp": f"{MONDAY}T04:15:00Z",
            },
            {  # local 07:45 -> late
                "idempotency_key": "l-1",
                "external_user_id": "L1",
                "direction": "in",
                "device_timestamp": f"{MONDAY}T04:45:00Z",
            },
        ]
    }
    assert (await client.post(f"{API}/gateway/events", json=batch, headers=key_headers)).json()[
        "accepted"
    ] == 2

    # process events -> 2 logs
    proc = (await client.post(f"{API}/attendance/process", headers=h)).json()
    assert proc == {"processed": 2, "logs_created": 2, "unmatched": 0}

    s = await _summary(client, h, sid, MONDAY)
    assert (s["present"], s["late"], s["absent"], s["total"]) == (1, 1, 0, 2)

    # absence sweep -> the non-scanner becomes absent
    sweep = (
        await client.post(
            f"{API}/attendance/sweep", json={"session_id": sid, "date": MONDAY}, headers=h
        )
    ).json()
    assert sweep["marked_absent"] == 1
    s = await _summary(client, h, sid, MONDAY)
    assert (s["present"], s["late"], s["absent"], s["total"]) == (1, 1, 1, 3)

    # duplicate scan: same student/session/day, new idempotency key -> no new log
    await client.post(
        f"{API}/gateway/events",
        json={
            "events": [
                {
                    "idempotency_key": "p-2",
                    "external_user_id": "P1",
                    "direction": "in",
                    "device_timestamp": f"{MONDAY}T04:20:00Z",
                }
            ]
        },
        headers=key_headers,
    )
    proc2 = (await client.post(f"{API}/attendance/process", headers=h)).json()
    assert proc2["logs_created"] == 0  # first scan already won
    s = await _summary(client, h, sid, MONDAY)
    assert s["present"] == 1  # unchanged

    # manual override: excuse the absent student
    r = await client.post(
        f"{API}/attendance/manual",
        json={
            "student_id": adm_absent,
            "session_id": sid,
            "date": MONDAY,
            "status": "excused",
            "note": "sick note",
        },
        headers=h,
    )
    assert r.status_code == 200 and r.json()["status"] == "excused"
    assert r.json()["source"] == "manual"
    s = await _summary(client, h, sid, MONDAY)
    assert (s["absent"], s["excused"]) == (0, 1)


async def test_sweep_skips_non_school_day(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    session = (
        await client.post(
            f"{API}/attendance/sessions",
            json={
                "name": "Morning",
                "session_type": "reporting",
                "start_time": "07:00:00",
                "end_time": "08:00:00",
                "active_weekdays": [0, 1, 2, 3, 4, 5, 6],
            },
            headers=h,
        )
    ).json()
    await _student(client, h, "X1")

    # Sunday -> weekend, not a school day
    sweep = (
        await client.post(
            f"{API}/attendance/sweep", json={"session_id": session["id"], "date": SUNDAY}, headers=h
        )
    ).json()
    assert sweep["marked_absent"] == 0
    assert sweep["skipped_reason"] == "not a school day"

    # add a holiday on the Monday -> also skipped
    await client.post(
        f"{API}/attendance/holidays", json={"date": MONDAY, "name": "Madaraka Day"}, headers=h
    )
    sweep2 = (
        await client.post(
            f"{API}/attendance/sweep", json={"session_id": session["id"], "date": MONDAY}, headers=h
        )
    ).json()
    assert sweep2["marked_absent"] == 0
    assert sweep2["skipped_reason"] == "not a school day"


async def test_session_window_validation(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    r = await client.post(
        f"{API}/attendance/sessions",
        json={
            "name": "Bad",
            "session_type": "reporting",
            "start_time": "08:00:00",
            "end_time": "07:00:00",  # before start
        },
        headers=_h(token, sub),
    )
    assert r.status_code == 422
