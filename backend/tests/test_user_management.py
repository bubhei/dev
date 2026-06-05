"""Integration tests for admin user management (role change, activate/deactivate).

Requires a migrated, seeded PostgreSQL (see conftest).
"""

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


async def _setup(client, superadmin_creds):
    admin = (await _login(client, **superadmin_creds)).json()["access_token"]
    auth = {"Authorization": f"Bearer {admin}"}
    sub = f"mgmt-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": "Mgmt", "subdomain": sub}, headers=auth)
    email = f"u-{sub}@bioattend.io"
    r = await client.post(
        f"{API}/users",
        json={"email": email, "password": "Temp12345!", "role_slug": "teacher"},
        headers={**auth, "X-Tenant-Subdomain": sub},
    )
    return sub, email, r.json()["id"], auth


async def test_change_role(client, superadmin_creds):
    sub, _email, uid, auth = await _setup(client, superadmin_creds)
    r = await client.patch(
        f"{API}/users/{uid}",
        json={"role_slug": "principal"},
        headers={**auth, "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "principal"


async def test_cannot_assign_super_admin(client, superadmin_creds):
    sub, _email, uid, auth = await _setup(client, superadmin_creds)
    r = await client.patch(
        f"{API}/users/{uid}",
        json={"role_slug": "super_admin"},
        headers={**auth, "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 422, r.text


async def test_deactivate_blocks_login_then_reactivate(client, superadmin_creds):
    sub, email, uid, auth = await _setup(client, superadmin_creds)
    h = {**auth, "X-Tenant-Subdomain": sub}

    d = await client.patch(f"{API}/users/{uid}", json={"is_active": False}, headers=h)
    assert d.status_code == 200 and d.json()["is_active"] is False
    assert (await _login(client, email, "Temp12345!", subdomain=sub)).status_code == 401

    a = await client.patch(f"{API}/users/{uid}", json={"is_active": True}, headers=h)
    assert a.status_code == 200 and a.json()["is_active"] is True


async def test_cannot_modify_own_account(client, superadmin_creds):
    sub, _email, _uid, auth = await _setup(client, superadmin_creds)
    me = await client.get(f"{API}/auth/me", headers=auth)
    my_id = me.json()["id"]
    r = await client.patch(
        f"{API}/users/{my_id}",
        json={"is_active": False},
        headers={**auth, "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 422, r.text


async def test_superadmin_user_search_across_schools(client, superadmin_creds):
    admin = (await _login(client, **superadmin_creds)).json()["access_token"]
    auth = {"Authorization": f"Bearer {admin}"}
    tag = uuid.uuid4().hex[:8]
    sub_a, sub_b = f"sa-{tag}", f"sb-{tag}"
    email_a = f"zara.{tag}@{sub_a}.ac.ke"
    email_b = f"zara.{tag}@{sub_b}.ac.ke"
    for sub, email in [(sub_a, email_a), (sub_b, email_b)]:
        await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=auth)
        await client.post(
            f"{API}/users",
            json={"email": email, "password": "Temp12345!", "full_name": f"Zara {tag}",
                  "role_slug": "teacher"},
            headers={**auth, "X-Tenant-Subdomain": sub},
        )

    r = await client.get(f"{API}/schools/user-search", params={"q": f"zara.{tag}"}, headers=auth)
    assert r.status_code == 200, r.text
    by_email = {u["email"]: u for u in r.json()}
    assert by_email[email_a]["school"]["subdomain"] == sub_a
    assert by_email[email_b]["school"]["subdomain"] == sub_b


async def test_user_search_filters_by_role_and_status(client, superadmin_creds):
    admin = (await _login(client, **superadmin_creds)).json()["access_token"]
    auth = {"Authorization": f"Bearer {admin}"}
    tag = uuid.uuid4().hex[:8]
    sub = f"flt-{tag}"
    await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=auth)
    th = {**auth, "X-Tenant-Subdomain": sub}
    # a principal and a teacher; deactivate the teacher
    await client.post(
        f"{API}/users",
        json={"email": f"principal.{tag}@{sub}.ac.ke", "password": "Temp12345!",
              "full_name": f"Pri {tag}", "role_slug": "principal"},
        headers=th,
    )
    tr = await client.post(
        f"{API}/users",
        json={"email": f"teacher.{tag}@{sub}.ac.ke", "password": "Temp12345!",
              "full_name": f"Tea {tag}", "role_slug": "teacher"},
        headers=th,
    )
    await client.patch(f"{API}/users/{tr.json()['id']}", json={"is_active": False}, headers=th)

    # filter by role -> only the principal
    r = await client.get(
        f"{API}/schools/user-search", params={"q": tag, "role": "principal"}, headers=auth
    )
    assert r.status_code == 200, r.text
    roles = {u["role"] for u in r.json()}
    assert roles == {"principal"}

    # filter by status=inactive -> only the deactivated teacher (within this tag)
    r = await client.get(
        f"{API}/schools/user-search", params={"q": tag, "is_active": "false"}, headers=auth
    )
    assert r.status_code == 200, r.text
    inactive = [u for u in r.json() if tag in u["email"]]
    assert inactive and all(u["is_active"] is False for u in inactive)

    # no criteria at all -> empty (never dumps everyone)
    r = await client.get(f"{API}/schools/user-search", headers=auth)
    assert r.status_code == 200 and r.json() == []


async def test_user_search_requires_superadmin(client, superadmin_creds):
    admin = (await _login(client, **superadmin_creds)).json()["access_token"]
    auth = {"Authorization": f"Bearer {admin}"}
    sub = f"ss-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=auth)
    email = f"sa-{sub}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": email, "password": "Temp12345!", "role_slug": "school_admin"},
        headers={**auth, "X-Tenant-Subdomain": sub},
    )
    tok = (await _login(client, email, "Temp12345!", subdomain=sub)).json()["access_token"]
    r = await client.get(
        f"{API}/schools/user-search",
        params={"q": "zara"},
        headers={"Authorization": f"Bearer {tok}", "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 403, r.text


async def test_viewer_cannot_manage_users(client, superadmin_creds):
    sub, _email, uid, auth = await _setup(client, superadmin_creds)
    viewer_email = f"viewer-{sub}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": viewer_email, "password": "Temp12345!", "role_slug": "viewer"},
        headers={**auth, "X-Tenant-Subdomain": sub},
    )
    # Viewer must change password first; do so, then attempt a privileged action.
    tok = (await _login(client, viewer_email, "Temp12345!", subdomain=sub)).json()["access_token"]
    vh = {"Authorization": f"Bearer {tok}", "X-Tenant-Subdomain": sub}
    await client.post(
        f"{API}/auth/change-password",
        json={"current_password": "Temp12345!", "new_password": "ViewerPass9!"},
        headers=vh,
    )
    r = await client.patch(f"{API}/users/{uid}", json={"role_slug": "principal"}, headers=vh)
    assert r.status_code == 403, r.text
