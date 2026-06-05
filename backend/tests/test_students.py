"""Integration tests for the student domain: CRUD, consent, CSV import,
guardian links, and tenant isolation. Requires a migrated, seeded Postgres."""

import uuid

import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"


async def _su_token(client, creds) -> str:
    r = await client.post(f"{API}/auth/login", json=creds)
    return r.json()["access_token"]


async def _setup_school_admin(client, su_token) -> tuple[str, str]:
    """Create a fresh school + a school_admin, return (admin_token, subdomain)."""
    sub = f"sch-{uuid.uuid4().hex[:8]}"
    su_auth = {"Authorization": f"Bearer {su_token}"}
    r = await client.post(f"{API}/schools", json={"name": sub, "subdomain": sub}, headers=su_auth)
    assert r.status_code == 201, r.text

    email = f"admin-{sub}@bioattend.io"
    r = await client.post(
        f"{API}/users",
        json={"email": email, "password": "Password123!", "role_slug": "school_admin"},
        headers={**su_auth, "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 201, r.text

    r = await client.post(
        f"{API}/auth/login",
        json={"email": email, "password": "Password123!"},
        headers={"X-Tenant-Subdomain": sub},
    )
    return r.json()["access_token"], sub


def _h(token: str, sub: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Tenant-Subdomain": sub}


async def test_student_crud_and_consent(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)

    klass = (await client.post(f"{API}/classes", json={"name": "Form 1"}, headers=h)).json()
    stream = (
        await client.post(f"{API}/streams", json={"class_id": klass["id"], "name": "A"}, headers=h)
    ).json()

    r = await client.post(
        f"{API}/students",
        json={
            "admission_number": "ADM001",
            "full_name": "Asha Otieno",
            "gender": "female",
            "class_id": klass["id"],
            "stream_id": stream["id"],
        },
        headers=h,
    )
    assert r.status_code == 201, r.text
    student = r.json()
    sid = student["id"]
    assert student["status"] == "active"

    # duplicate admission number -> 409
    dup = await client.post(
        f"{API}/students",
        json={"admission_number": "ADM001", "full_name": "Other"},
        headers=h,
    )
    assert dup.status_code == 409

    # list (paginated)
    page = (await client.get(f"{API}/students?limit=10", headers=h)).json()
    assert page["total"] == 1 and len(page["items"]) == 1

    # update
    r = await client.patch(f"{API}/students/{sid}", json={"status": "inactive"}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "inactive"

    # consent: auto-created pending -> grant
    c = (await client.get(f"{API}/students/{sid}/consent", headers=h)).json()
    assert c["status"] == "pending"
    c = await client.put(
        f"{API}/students/{sid}/consent",
        json={"status": "granted", "granted_by": "Parent: Jane"},
        headers=h,
    )
    assert c.status_code == 200 and c.json()["status"] == "granted"

    # soft delete
    assert (await client.delete(f"{API}/students/{sid}", headers=h)).status_code == 204
    assert (await client.get(f"{API}/students/{sid}", headers=h)).status_code == 404


async def test_guardian_link(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)

    sid = (
        await client.post(
            f"{API}/students",
            json={"admission_number": "ADM100", "full_name": "Brian Kamau"},
            headers=h,
        )
    ).json()["id"]

    # phone normalized from local format
    g = await client.post(
        f"{API}/guardians",
        json={"name": "Jane Kamau", "phone": "0712345678", "relationship": "mother"},
        headers=h,
    )
    assert g.status_code == 201, g.text
    assert g.json()["phone"] == "+254712345678"
    gid = g.json()["id"]

    link = await client.post(
        f"{API}/students/{sid}/guardians",
        json={"guardian_id": gid, "is_primary": True, "priority": 1},
        headers=h,
    )
    assert link.status_code == 201, link.text

    listed = (await client.get(f"{API}/students/{sid}/guardians", headers=h)).json()
    assert len(listed) == 1 and listed[0]["is_primary"] is True

    assert (
        await client.delete(f"{API}/students/{sid}/guardians/{gid}", headers=h)
    ).status_code == 204


async def test_invalid_phone_rejected(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    r = await client.post(
        f"{API}/guardians",
        json={"name": "X", "phone": "12345"},
        headers=_h(token, sub),
    )
    assert r.status_code == 422


async def test_csv_import_dedupe(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    await client.post(f"{API}/classes", json={"name": "Form 2"}, headers=h)

    # pre-existing student to exercise dedupe
    await client.post(
        f"{API}/students",
        json={"admission_number": "DUP1", "full_name": "Existing"},
        headers=h,
    )

    csv_text = (
        "admission_number,full_name,gender,class\n"
        "NEW1,New One,male,Form 2\n"  # ok
        "DUP1,Dupe,,\n"  # skipped (already exists)
        "NEW2,,,\n"  # error (missing name)
        "NEW3,Bad Class,,Form 9\n"  # error (unknown class)
    )
    r = await client.post(
        f"{API}/students/import",
        files={"file": ("students.csv", csv_text.encode(), "text/csv")},
        headers=h,
    )
    assert r.status_code == 200, r.text
    result = r.json()
    assert result["created"] == 1
    assert result["skipped"] == 1
    assert len(result["errors"]) == 2


async def test_tenant_isolation_students(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    tok_a, sub_a = await _setup_school_admin(client, su)
    tok_b, sub_b = await _setup_school_admin(client, su)

    await client.post(
        f"{API}/students",
        json={"admission_number": "A1", "full_name": "Alpha Student"},
        headers=_h(tok_a, sub_a),
    )
    await client.post(
        f"{API}/students",
        json={"admission_number": "B1", "full_name": "Beta Student"},
        headers=_h(tok_b, sub_b),
    )

    page_a = (await client.get(f"{API}/students", headers=_h(tok_a, sub_a))).json()
    names = {s["full_name"] for s in page_a["items"]}
    assert "Alpha Student" in names
    assert "Beta Student" not in names  # RLS isolation
