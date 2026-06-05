"""End-to-end auth + multi-tenancy + RLS isolation tests.

Requires a migrated, seeded PostgreSQL (see conftest). Tenancy is driven in
tests via the X-Tenant-Subdomain header, which the resolver honors.
"""

import uuid

import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"


async def _login(client, email, password, subdomain=None):
    headers = {"X-Tenant-Subdomain": subdomain} if subdomain else {}
    resp = await client.post(
        f"{API}/auth/login",
        json={"email": email, "password": password},
        headers=headers,
    )
    return resp


async def test_superadmin_login_and_me(client, superadmin_creds):
    resp = await _login(client, **superadmin_creds)
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]

    me = await client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "super_admin"
    assert me.json()["school_id"] is None


async def test_tenant_isolation_between_schools(client, superadmin_creds):
    """Two schools, each with an admin; neither can see the other's users."""
    admin_token = (await _login(client, **superadmin_creds)).json()["access_token"]
    auth = {"Authorization": f"Bearer {admin_token}"}

    # unique subdomains per run
    sub_a = f"alpha-{uuid.uuid4().hex[:8]}"
    sub_b = f"beta-{uuid.uuid4().hex[:8]}"
    for name, sub in [("Alpha School", sub_a), ("Beta School", sub_b)]:
        r = await client.post(f"{API}/schools", json={"name": name, "subdomain": sub}, headers=auth)
        assert r.status_code == 201, r.text

    # super admin creates a school_admin in each school (scoped by subdomain)
    async def make_admin(sub, email):
        r = await client.post(
            f"{API}/users",
            json={"email": email, "password": "Password123!", "role_slug": "school_admin"},
            headers={**auth, "X-Tenant-Subdomain": sub},
        )
        assert r.status_code == 201, r.text

    email_a = f"admin-{sub_a}@bioattend.io"
    email_b = f"admin-{sub_b}@bioattend.io"
    await make_admin(sub_a, email_a)
    await make_admin(sub_b, email_b)

    # each school admin logs in on their own subdomain
    tok_a = (await _login(client, email_a, "Password123!", subdomain=sub_a)).json()["access_token"]

    # admin A lists users -> sees only school A's users (RLS), not admin B
    r = await client.get(
        f"{API}/users",
        headers={"Authorization": f"Bearer {tok_a}", "X-Tenant-Subdomain": sub_a},
    )
    assert r.status_code == 200, r.text
    emails = {u["email"] for u in r.json()}
    assert email_a in emails
    assert email_b not in emails  # <-- tenant isolation enforced by Postgres RLS


async def test_permission_denied_for_viewer(client, superadmin_creds):
    """A viewer cannot create users."""
    admin_token = (await _login(client, **superadmin_creds)).json()["access_token"]
    auth = {"Authorization": f"Bearer {admin_token}"}
    sub = f"gamma-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": "Gamma", "subdomain": sub}, headers=auth)

    viewer_email = f"viewer-{sub}@bioattend.io"
    r = await client.post(
        f"{API}/users",
        json={"email": viewer_email, "password": "Password123!", "role_slug": "viewer"},
        headers={**auth, "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 201, r.text

    viewer_tok = (await _login(client, viewer_email, "Password123!", subdomain=sub)).json()[
        "access_token"
    ]
    r = await client.post(
        f"{API}/users",
        json={"email": "x@x.example", "password": "Password123!", "role_slug": "teacher"},
        headers={"Authorization": f"Bearer {viewer_tok}", "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 403, r.text
