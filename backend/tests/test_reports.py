"""Integration tests for reporting: generate each type, formats, download."""

import io
import uuid

import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"
MONDAY = "2026-06-01"
PRESENT_TS = f"{MONDAY}T04:15:00Z"
LATE_TS = f"{MONDAY}T04:45:00Z"


async def _su_token(client, creds) -> str:
    return (await client.post(f"{API}/auth/login", json=creds)).json()["access_token"]


async def _setup_school_admin(client, su_token) -> tuple[str, str]:
    sub = f"rpt-{uuid.uuid4().hex[:8]}"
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


async def _seed_attendance(client, h) -> str:
    """One present, one late, one absent (after sweep). Returns session id."""
    sid = (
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
    for adm in ("P1", "L1", "A1"):
        await client.post(
            f"{API}/students", json={"admission_number": adm, "full_name": adm}, headers=h
        )
    dev = (
        await client.post(
            f"{API}/devices", json={"serial_number": f"ZK-{uuid.uuid4().hex[:6]}"}, headers=h
        )
    ).json()
    kh = {"X-Device-Key": dev["api_key"]}
    await client.post(
        f"{API}/gateway/events",
        json={
            "events": [
                {
                    "idempotency_key": "p",
                    "external_user_id": "P1",
                    "direction": "in",
                    "device_timestamp": PRESENT_TS,
                },
                {
                    "idempotency_key": "l",
                    "external_user_id": "L1",
                    "direction": "in",
                    "device_timestamp": LATE_TS,
                },
            ]
        },
        headers=kh,
    )
    await client.post(f"{API}/attendance/process", headers=h)
    await client.post(
        f"{API}/attendance/sweep", json={"session_id": sid, "date": MONDAY}, headers=h
    )
    return sid


async def test_daily_attendance_csv_and_download(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    sid = await _seed_attendance(client, h)

    r = await client.post(
        f"{API}/reports",
        json={
            "report_type": "daily_attendance",
            "fmt": "csv",
            "params": {"date": MONDAY, "session_id": sid},
        },
        headers=h,
    )
    assert r.status_code == 201, r.text
    report = r.json()
    assert report["status"] == "ready"
    assert report["row_count"] == 3  # present + late + absent
    assert report["filename"].endswith(".csv")

    dl = await client.get(f"{API}/reports/{report['id']}/download", headers=h)
    assert dl.status_code == 200
    assert dl.headers["content-type"].startswith("text/csv")
    text = dl.text
    assert "admission_number" in text and "P1" in text and "L1" in text and "A1" in text


async def test_absence_and_late_reports(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    sid = await _seed_attendance(client, h)

    absence = (
        await client.post(
            f"{API}/reports",
            json={
                "report_type": "absence",
                "fmt": "json",
                "params": {"date": MONDAY, "session_id": sid},
            },
            headers=h,
        )
    ).json()
    assert absence["row_count"] == 1  # A1 only

    late = (
        await client.post(
            f"{API}/reports",
            json={
                "report_type": "late",
                "fmt": "json",
                "params": {"date": MONDAY, "session_id": sid},
            },
            headers=h,
        )
    ).json()
    assert late["row_count"] == 1  # L1 only


async def test_school_summary_xlsx(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    await _seed_attendance(client, h)

    r = await client.post(
        f"{API}/reports",
        json={"report_type": "school_summary", "fmt": "xlsx", "params": {"date": MONDAY}},
        headers=h,
    )
    assert r.status_code == 201, r.text
    rid = r.json()["id"]

    dl = await client.get(f"{API}/reports/{rid}/download", headers=h)
    assert dl.status_code == 200
    assert "spreadsheetml" in dl.headers["content-type"]
    # valid xlsx is a zip starting with PK
    assert dl.content[:2] == b"PK"

    # verify with openpyxl
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(dl.content))
    ws = wb.active
    header = [c.value for c in ws[1]]
    assert header == ["session", "present", "late", "absent", "excused", "total"]


async def test_device_activity_report(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    await _seed_attendance(client, h)  # creates a device with 2 events

    r = await client.post(
        f"{API}/reports",
        json={"report_type": "device_activity", "fmt": "json", "params": {}},
        headers=h,
    )
    assert r.status_code == 201
    assert r.json()["row_count"] == 1  # one device


async def test_bad_params_rejected(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    # daily_attendance needs date + session_id
    r = await client.post(
        f"{API}/reports",
        json={"report_type": "daily_attendance", "fmt": "csv", "params": {}},
        headers=_h(token, sub),
    )
    assert r.status_code == 422


async def test_reports_tenant_isolation(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    tok_a, sub_a = await _setup_school_admin(client, su)
    tok_b, sub_b = await _setup_school_admin(client, su)

    rid = (
        await client.post(
            f"{API}/reports",
            json={"report_type": "device_activity", "fmt": "json", "params": {}},
            headers=_h(tok_a, sub_a),
        )
    ).json()["id"]

    # school B cannot see or download school A's report
    assert (await client.get(f"{API}/reports/{rid}", headers=_h(tok_b, sub_b))).status_code == 404
    assert (
        await client.get(f"{API}/reports/{rid}/download", headers=_h(tok_b, sub_b))
    ).status_code == 404
