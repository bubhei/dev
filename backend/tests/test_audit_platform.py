"""Integration tests for the super-admin platform-wide audit log."""

import uuid

import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"


async def _login(client, email, password, subdomain=None):
    headers = {"X-Tenant-Subdomain": subdomain} if subdomain else {}
    return await client.post(
        f"{API}/auth/login",
        json={"email": email, "password": password},
        headers=headers,
    )


async def test_platform_audit_captures_cross_school_actions(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}

    # Generate an auditable action in a fresh school (creating a user).
    sub = f"aud-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=sa_auth)
    email = f"u-{sub}@bioattend.io"
    cu = await client.post(
        f"{API}/users",
        json={"email": email, "password": "Password123!", "role_slug": "teacher"},
        headers={**sa_auth, "X-Tenant-Subdomain": sub},
    )
    uid = cu.json()["id"]
    # And a platform-level action: revoke that user from the active-users view.
    await client.patch(f"{API}/active-users/{uid}", json={"is_active": False}, headers=sa_auth)

    page = (await client.get(f"{API}/audit-logs/platform", headers=sa_auth)).json()
    assert page["total"] >= 1
    actions = {item["action"] for item in page["items"]}
    # The revoke we just did should be near the top (ordered by recency).
    assert "user.access_revoked" in actions
    revoke = next(i for i in page["items"] if i["action"] == "user.access_revoked")
    assert revoke["entity_type"] == "user"
    assert "actor_label" in revoke and "created_at" in revoke


async def test_platform_audit_filters(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    # filter by action
    r = await client.get(
        f"{API}/audit-logs/platform", params={"action": "user.access_revoked"}, headers=sa_auth
    )
    assert r.status_code == 200
    assert all(i["action"] == "user.access_revoked" for i in r.json()["items"])


async def test_platform_audit_requires_super_admin(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    sub = f"aud-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=sa_auth)
    email = f"adm-{sub}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": email, "password": "Password123!", "role_slug": "school_admin"},
        headers={**sa_auth, "X-Tenant-Subdomain": sub},
    )
    tok = (await _login(client, email, "Password123!", subdomain=sub)).json()["access_token"]
    r = await client.get(
        f"{API}/audit-logs/platform",
        headers={"Authorization": f"Bearer {tok}", "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 403
