"""Integration tests for per-school RBAC: seeded role copies, custom roles,
the super-admin allowed-permissions pool, and tenant isolation."""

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
    """Return (subdomain, super_admin_headers_for_school, school_admin_headers)."""
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}
    sub = f"rbac-{uuid.uuid4().hex[:8]}"
    await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=sa_auth)
    email = f"admin-{sub}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": email, "password": "Password123!", "role_slug": "school_admin"},
        headers={**sa_auth, "X-Tenant-Subdomain": sub},
    )
    tok = (await _login(client, email, "Password123!", subdomain=sub)).json()["access_token"]
    sa_school = {**sa_auth, "X-Tenant-Subdomain": sub}
    admin_h = {"Authorization": f"Bearer {tok}", "X-Tenant-Subdomain": sub}
    return sub, sa_school, admin_h


async def test_new_school_seeded_with_editable_role_copies(client, superadmin_creds):
    sub, _sa, h = await _setup(client, superadmin_creds)
    roles = (await client.get(f"{API}/roles", headers=h)).json()
    by_slug = {r["slug"] for r in roles}
    assert {"school_admin", "principal", "teacher", "attendance_officer", "viewer"} <= by_slug
    # Every listed role belongs to THIS school and is editable (not a global template).
    assert all(r["school_id"] is not None and r["is_system"] is False for r in roles)
    teacher = next(r for r in roles if r["slug"] == "teacher")
    assert "attendance:edit" in teacher["permissions"]


async def test_create_assign_and_enforce_custom_role(client, superadmin_creds):
    sub, _sa, h = await _setup(client, superadmin_creds)
    role = (
        await client.post(
            f"{API}/roles",
            json={"name": "Gate Marshal", "permissions": ["students:read"]},
            headers=h,
        )
    ).json()
    email = f"marshal-{sub}@bioattend.io"
    await client.post(
        f"{API}/users",
        json={"email": email, "password": "Password123!", "role_slug": role["slug"]},
        headers=h,
    )
    utok = (await _login(client, email, "Password123!", subdomain=sub)).json()["access_token"]
    uh = {"Authorization": f"Bearer {utok}", "X-Tenant-Subdomain": sub}

    # Lacks students:manage -> cannot create a student.
    assert (
        await client.post(
            f"{API}/students", json={"admission_number": "X1", "full_name": "X"}, headers=uh
        )
    ).status_code == 403
    # Grant it on the role, and the same user can now create one.
    await client.patch(
        f"{API}/roles/{role['id']}",
        json={"permissions": ["students:read", "students:manage"]},
        headers=h,
    )
    assert (
        await client.post(
            f"{API}/students", json={"admission_number": "X1", "full_name": "X"}, headers=uh
        )
    ).status_code == 201


async def test_super_admin_can_create_role_for_school(client, superadmin_creds):
    sub, sa, _h = await _setup(client, superadmin_creds)
    r = await client.post(
        f"{API}/roles", json={"name": "SA Made", "permissions": ["reports:read"]}, headers=sa
    )
    assert r.status_code == 201, r.text


async def test_allowed_pool_restricts_school_admin(client, superadmin_creds):
    sub, sa, h = await _setup(client, superadmin_creds)
    # Super admin restricts the school to students permissions only.
    put = await client.put(
        f"{API}/roles/allowed-permissions",
        json={"restricted": True, "allowed": ["students:read", "students:manage"]},
        headers=sa,
    )
    assert put.status_code == 200 and put.json()["restricted"] is True

    # School admin sees the pool...
    pool = (await client.get(f"{API}/roles/allowed-permissions", headers=h)).json()
    assert set(pool["allowed"]) == {"students:read", "students:manage"}

    # ...and cannot grant a permission outside it.
    denied = await client.post(
        f"{API}/roles", json={"name": "Too Much", "permissions": ["attendance:edit"]}, headers=h
    )
    assert denied.status_code == 422, denied.text
    # Within the pool is fine.
    ok = await client.post(
        f"{API}/roles", json={"name": "Just Right", "permissions": ["students:read"]}, headers=h
    )
    assert ok.status_code == 201, ok.text


async def test_only_super_admin_sets_pool(client, superadmin_creds):
    sub, sa, h = await _setup(client, superadmin_creds)
    r = await client.put(
        f"{API}/roles/allowed-permissions",
        json={"restricted": True, "allowed": ["students:read"]},
        headers=h,  # school admin, not super admin
    )
    assert r.status_code == 403, r.text


async def test_role_isolation_between_schools(client, superadmin_creds):
    sub_a, _sa_a, ha = await _setup(client, superadmin_creds)
    sub_b, _sa_b, hb = await _setup(client, superadmin_creds)
    ra = (
        await client.post(
            f"{API}/roles", json={"name": "Custom A", "permissions": ["students:read"]}, headers=ha
        )
    ).json()
    b_roles = (await client.get(f"{API}/roles", headers=hb)).json()
    assert ra["id"] not in {r["id"] for r in b_roles}
    assert all(r["school_id"] != ra["school_id"] for r in b_roles)


async def test_delete_role_blocked_while_in_use(client, superadmin_creds):
    sub, _sa, h = await _setup(client, superadmin_creds)
    role = (
        await client.post(
            f"{API}/roles", json={"name": "Temp Role", "permissions": ["students:read"]}, headers=h
        )
    ).json()
    await client.post(
        f"{API}/users",
        json={
            "email": f"t-{sub}@bioattend.io",
            "password": "Password123!",
            "role_slug": role["slug"],
        },
        headers=h,
    )
    blocked = await client.delete(f"{API}/roles/{role['id']}", headers=h)
    assert blocked.status_code == 409, blocked.text


async def test_super_admin_edits_template_and_new_school_inherits(client, superadmin_creds):
    sa = (await _login(client, **superadmin_creds)).json()["access_token"]
    sa_auth = {"Authorization": f"Bearer {sa}"}

    templates = (await client.get(f"{API}/role-templates", headers=sa_auth)).json()
    teacher_tpl = next(t for t in templates if t["slug"] == "teacher")
    assert teacher_tpl["school_id"] is None
    original = teacher_tpl["permissions"]

    try:
        # Change the Teacher template to a minimal permission set.
        upd = await client.patch(
            f"{API}/role-templates/{teacher_tpl['id']}",
            json={"permissions": ["students:read"]},
            headers=sa_auth,
        )
        assert upd.status_code == 200 and set(upd.json()["permissions"]) == {"students:read"}

        # A brand-new school's seeded Teacher copy reflects the edited template.
        sub = f"tpl-{uuid.uuid4().hex[:8]}"
        await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=sa_auth)
        roles = (
            await client.get(f"{API}/roles", headers={**sa_auth, "X-Tenant-Subdomain": sub})
        ).json()
        teacher_copy = next(r for r in roles if r["slug"] == "teacher")
        assert set(teacher_copy["permissions"]) == {"students:read"}
    finally:
        # Restore the shared template so other tests see the default permissions.
        await client.patch(
            f"{API}/role-templates/{teacher_tpl['id']}",
            json={"permissions": original},
            headers=sa_auth,
        )


async def test_school_admin_cannot_access_templates(client, superadmin_creds):
    sub, _sa, h = await _setup(client, superadmin_creds)
    assert (await client.get(f"{API}/role-templates", headers=h)).status_code == 403


async def test_viewer_cannot_manage_roles(client, superadmin_creds):
    sub, _sa, h = await _setup(client, superadmin_creds)
    await client.post(
        f"{API}/users",
        json={"email": f"v-{sub}@bioattend.io", "password": "Password123!", "role_slug": "viewer"},
        headers=h,
    )
    vtok = (await _login(client, f"v-{sub}@bioattend.io", "Password123!", subdomain=sub)).json()[
        "access_token"
    ]
    vh = {"Authorization": f"Bearer {vtok}", "X-Tenant-Subdomain": sub}
    r = await client.post(f"{API}/roles", json={"name": "Nope", "permissions": []}, headers=vh)
    assert r.status_code == 403, r.text
