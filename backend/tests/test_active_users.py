"""Integration tests for the platform-wide active-users directory (super admin)."""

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


async def _school_with_user(client, sa_auth):
    sub = f"act-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=sa_auth)
    email = f"u-{sub}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": email, "password": "Password123!", "role_slug": "teacher"},
        headers={**sa_auth, "X-Tenant-Subdomain": sub},
    )
    return sub, email


async def test_active_users_directory_signed_in_and_online(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    sub, email = await _school_with_user(client, sa_auth)

    # The user signs in (creates a session) and makes a request (sets last_seen).
    tok = (await _login(client, email, "Password123!", subdomain=sub)).json()["access_token"]
    me = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {tok}", "X-Tenant-Subdomain": sub}
    )
    assert me.status_code == 200

    rows = (await client.get(f"{API}/active-users", headers=sa_auth)).json()
    row = next(r for r in rows if r["email"] == email)
    assert row["signed_in"] is True
    assert row["online"] is True  # just made a request
    assert row["school"]["subdomain"] == sub
    assert row["session_count"] >= 1


async def test_summary_counts(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    sub, email = await _school_with_user(client, sa_auth)
    await _login(client, email, "Password123!", subdomain=sub)

    s = await client.get(f"{API}/active-users/summary", headers=sa_auth)
    assert s.status_code == 200
    body = s.json()
    assert body["total_active"] >= 1
    assert body["signed_in"] >= 1
    assert set(body.keys()) == {"total_active", "signed_in", "online"}


async def test_filters_signed_in_and_school_and_role(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    sub, email = await _school_with_user(client, sa_auth)
    await _login(client, email, "Password123!", subdomain=sub)

    # filter by this school + role teacher -> the user appears
    r = await client.get(
        f"{API}/active-users",
        params={"role": "teacher", "q": email.split("@")[0]},
        headers=sa_auth,
    )
    assert any(u["email"] == email for u in r.json())

    # signed_in=false should exclude this just-signed-in user
    r = await client.get(f"{API}/active-users", params={"signed_in": "false"}, headers=sa_auth)
    assert all(u["email"] != email for u in r.json())


async def test_super_admin_revokes_and_restores_access(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    sub, email = await _school_with_user(client, sa_auth)
    login = await _login(client, email, "Password123!", subdomain=sub)
    uh = {"Authorization": f"Bearer {login.json()['access_token']}", "X-Tenant-Subdomain": sub}
    uid = (await client.get(f"{API}/auth/me", headers=uh)).json()["id"]

    # Revoke cross-school from the platform directory.
    r = await client.patch(f"{API}/active-users/{uid}", json={"is_active": False}, headers=sa_auth)
    assert r.status_code == 200 and r.json()["is_active"] is False

    # The user can no longer sign in.
    assert (await _login(client, email, "Password123!", subdomain=sub)).status_code == 401
    # They appear under the inactive filter, not the active one.
    active = (await client.get(f"{API}/active-users", headers=sa_auth)).json()
    assert all(u["id"] != uid for u in active)
    inactive = (
        await client.get(f"{API}/active-users", params={"is_active": "false"}, headers=sa_auth)
    ).json()
    assert any(u["id"] == uid for u in inactive)

    # Restore re-enables login.
    r = await client.patch(f"{API}/active-users/{uid}", json={"is_active": True}, headers=sa_auth)
    assert r.status_code == 200 and r.json()["is_active"] is True
    assert (await _login(client, email, "Password123!", subdomain=sub)).status_code == 200


async def test_cannot_revoke_self(client, superadmin_creds):
    sa_resp = await _login(client, **superadmin_creds)
    sa_auth = {"Authorization": f"Bearer {sa_resp.json()['access_token']}"}
    me = (await client.get(f"{API}/auth/me", headers=sa_auth)).json()
    r = await client.patch(
        f"{API}/active-users/{me['id']}", json={"is_active": False}, headers=sa_auth
    )
    assert r.status_code == 422, r.text


async def test_non_super_admin_cannot_revoke(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    sub, email = await _school_with_user(client, sa_auth)
    victim_id = (
        await client.get(
            f"{API}/active-users", params={"q": email.split("@")[0]}, headers=sa_auth
        )
    ).json()[0]["id"]
    # a school admin in another school may not revoke
    sub2 = f"act-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": sub2, "subdomain": sub2}, headers=sa_auth)
    adm_email = f"adm-{sub2}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": adm_email, "password": "Password123!", "role_slug": "school_admin"},
        headers={**sa_auth, "X-Tenant-Subdomain": sub2},
    )
    tok = (await _login(client, adm_email, "Password123!", subdomain=sub2)).json()["access_token"]
    r = await client.patch(
        f"{API}/active-users/{victim_id}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {tok}", "X-Tenant-Subdomain": sub2},
    )
    assert r.status_code == 403, r.text


async def test_requires_super_admin(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    sub = f"act-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=sa_auth)
    email = f"admin-{sub}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": email, "password": "Password123!", "role_slug": "school_admin"},
        headers={**sa_auth, "X-Tenant-Subdomain": sub},
    )
    tok = (await _login(client, email, "Password123!", subdomain=sub)).json()["access_token"]
    r = await client.get(
        f"{API}/active-users",
        headers={"Authorization": f"Bearer {tok}", "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 403
