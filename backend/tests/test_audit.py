"""Integration tests for the audit log: events recorded, append-only
immutability, and tenant isolation."""

import uuid

import pytest
from sqlalchemy import text

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"


async def _su_token(client, creds) -> str:
    return (await client.post(f"{API}/auth/login", json=creds)).json()["access_token"]


async def _setup_school_admin(client, su_token) -> tuple[str, str]:
    sub = f"aud-{uuid.uuid4().hex[:8]}"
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


async def _actions(client, h) -> set[str]:
    page = (await client.get(f"{API}/audit-logs?limit=200", headers=h)).json()
    return {a["action"] for a in page["items"]}


async def test_actions_are_audited(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)

    # device.register
    dev = (
        await client.post(
            f"{API}/devices", json={"serial_number": f"ZK-{uuid.uuid4().hex[:6]}"}, headers=h
        )
    ).json()
    # consent.update (needs a student)
    sid = (
        await client.post(
            f"{API}/students", json={"admission_number": "S1", "full_name": "S One"}, headers=h
        )
    ).json()["id"]
    await client.put(
        f"{API}/students/{sid}/consent",
        json={"status": "granted", "granted_by": "Parent"},
        headers=h,
    )
    # device.revoke
    await client.post(f"{API}/devices/{dev['id']}/revoke", headers=h)
    # report.generate + report.download
    rep = (
        await client.post(
            f"{API}/reports",
            json={"report_type": "device_activity", "fmt": "json", "params": {}},
            headers=h,
        )
    ).json()
    await client.get(f"{API}/reports/{rep['id']}/download", headers=h)

    actions = await _actions(client, h)
    # the school admin's own login is audited too
    assert {
        "auth.login",
        "device.register",
        "device.revoke",
        "consent.update",
        "report.generate",
        "report.download",
    } <= actions

    # entries carry actor + ip
    page = (await client.get(f"{API}/audit-logs?action=device.register", headers=h)).json()
    entry = page["items"][0]
    assert entry["actor_label"].startswith("admin-")
    assert entry["entity_type"] == "device"


async def test_audit_log_is_append_only(client, superadmin_creds):
    """The DB trigger blocks UPDATE/DELETE on audit_logs."""
    from app.core.db import engine

    async with engine.begin() as conn:
        # app_runtime connection; elevate so RLS doesn't hide rows, then try to mutate
        await conn.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))
        with pytest.raises(Exception) as exc:
            await conn.execute(text("UPDATE audit_logs SET action = 'tampered'"))
        assert "append-only" in str(exc.value).lower()

    async with engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.is_superuser', 'on', true)"))
        with pytest.raises(Exception) as exc:
            await conn.execute(text("DELETE FROM audit_logs"))
        assert "append-only" in str(exc.value).lower()


async def test_audit_tenant_isolation(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    tok_a, sub_a = await _setup_school_admin(client, su)
    tok_b, sub_b = await _setup_school_admin(client, su)

    # generate an auditable action in school A
    await client.post(
        f"{API}/devices",
        json={"serial_number": f"ZK-{uuid.uuid4().hex[:6]}"},
        headers=_h(tok_a, sub_a),
    )

    a_count = (
        await client.get(f"{API}/audit-logs?action=device.register", headers=_h(tok_a, sub_a))
    ).json()["total"]
    b_count = (
        await client.get(f"{API}/audit-logs?action=device.register", headers=_h(tok_b, sub_b))
    ).json()["total"]
    assert a_count >= 1
    assert b_count == 0  # school B sees none of school A's audit entries
