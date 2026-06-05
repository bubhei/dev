"""Integration tests for password reset (admin-triggered + self-service).

Requires a migrated, seeded PostgreSQL (see conftest).
"""

import re
import uuid

import pytest

from app.services import password_reset as pr_service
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


async def _new_school_user(client, superadmin_creds, role="teacher", password="Temp12345!"):
    """Create a school + one user; return (subdomain, email, user_id, admin_auth)."""
    admin = (await _login(client, **superadmin_creds)).json()["access_token"]
    auth = {"Authorization": f"Bearer {admin}"}
    sub = f"pwd-{uuid.uuid4().hex[:8]}"
    r = await client.post(f"{API}/schools", json={"name": "PW", "subdomain": sub}, headers=auth)
    assert r.status_code == 201, r.text
    email = f"u-{sub}@bioattend.io"
    r = await client.post(
        f"{API}/users",
        json={"email": email, "password": password, "role_slug": role},
        headers={**auth, "X-Tenant-Subdomain": sub},
    )
    assert r.status_code == 201, r.text
    return sub, email, r.json()["id"], auth


async def test_admin_reset_forces_change_invalidates_old_and_gates(client, superadmin_creds):
    sub, email, uid, auth = await _new_school_user(client, superadmin_creds)

    # A freshly created user can act immediately (no forced change on create).
    tok0 = (await _login(client, email, "Temp12345!", subdomain=sub)).json()["access_token"]
    h0 = {"Authorization": f"Bearer {tok0}", "X-Tenant-Subdomain": sub}
    assert (await client.get(f"{API}/students?limit=1&offset=0", headers=h0)).status_code == 200

    # Admin resets -> a new temp password is returned once.
    rr = await client.post(
        f"{API}/users/{uid}/reset-password", headers={**auth, "X-Tenant-Subdomain": sub}
    )
    assert rr.status_code == 200, rr.text
    temp = rr.json()["temporary_password"]
    assert temp and rr.json()["email"] == email

    # Old password no longer works; the temp does and re-forces a change.
    assert (await _login(client, email, "Temp12345!", subdomain=sub)).status_code == 401
    login = await _login(client, email, temp, subdomain=sub)
    assert login.status_code == 200, login.text
    h = {"Authorization": f"Bearer {login.json()['access_token']}", "X-Tenant-Subdomain": sub}

    # The forced-change gate blocks business endpoints until the password changes.
    assert (await client.get(f"{API}/auth/me", headers=h)).json()["must_change_password"] is True
    assert (await client.get(f"{API}/students?limit=1&offset=0", headers=h)).status_code == 403
    cp = await client.post(
        f"{API}/auth/change-password",
        json={"current_password": temp, "new_password": "BrandNew99!"},
        headers=h,
    )
    assert cp.status_code == 200, cp.text
    assert cp.json()["must_change_password"] is False
    assert (await client.get(f"{API}/students?limit=1&offset=0", headers=h)).status_code == 200


async def test_self_service_forgot_and_reset(client, superadmin_creds, monkeypatch):
    sub, email, _uid, _auth = await _new_school_user(client, superadmin_creds)

    # Capture the emailed reset link instead of actually sending.
    captured = {}

    async def fake_send_email(to, subject, text):
        captured["to"] = to
        captured["text"] = text
        from app.services.providers import SendResult

        return SendResult(ok=True, provider_message_id="test")

    monkeypatch.setattr(pr_service.providers, "send_email", fake_send_email)

    # Unknown email and real email both return 202 (no enumeration).
    r1 = await client.post(
        f"{API}/auth/forgot-password",
        json={"email": "ghost@nowhere.io"},
        headers={"X-Tenant-Subdomain": sub},
    )
    assert r1.status_code == 202
    r2 = await client.post(
        f"{API}/auth/forgot-password",
        json={"email": email},
        headers={"X-Tenant-Subdomain": sub},
    )
    assert r2.status_code == 202
    assert captured.get("to") == email  # only the real account triggered a send

    token = re.search(r"token=(\S+)", captured["text"]).group(1)

    # Complete the reset, then the new password works and the token is single-use.
    ok = await client.post(
        f"{API}/auth/reset-password", json={"token": token, "new_password": "ResetByLink9!"}
    )
    assert ok.status_code == 200, ok.text
    assert (await _login(client, email, "ResetByLink9!", subdomain=sub)).status_code == 200
    reuse = await client.post(
        f"{API}/auth/reset-password", json={"token": token, "new_password": "Another9!"}
    )
    assert reuse.status_code == 400  # already used


async def test_reset_password_with_bad_token(client):
    r = await client.post(
        f"{API}/auth/reset-password",
        json={"token": "not-a-real-token", "new_password": "Whatever9!"},
    )
    assert r.status_code == 400
