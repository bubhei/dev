"""Integration tests for the device domain and gateway:
registration, device API-key auth, idempotent ingestion, revocation, isolation."""

import uuid

import pytest

from tests.conftest import requires_db

pytestmark = [pytest.mark.asyncio, requires_db]

API = "/api/v1"


async def _su_token(client, creds) -> str:
    r = await client.post(f"{API}/auth/login", json=creds)
    return r.json()["access_token"]


async def _setup_school_admin(client, su_token) -> tuple[str, str]:
    sub = f"dev-{uuid.uuid4().hex[:8]}"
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


async def _register_device(client, h, serial: str) -> dict:
    r = await client.post(
        f"{API}/devices", json={"serial_number": serial, "name": "Gate Reader"}, headers=h
    )
    assert r.status_code == 201, r.text
    return r.json()


async def test_device_registration_returns_key_once(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    dev = await _register_device(client, h, f"ZK-{uuid.uuid4().hex[:6]}")
    assert "." in dev["api_key"]  # {key_id}.{secret}
    assert dev["status"] == "active"

    # listing never exposes the key
    listed = (await client.get(f"{API}/devices", headers=h)).json()
    assert all("api_key" not in d for d in listed)


async def test_gateway_heartbeat_and_idempotent_ingest(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    dev = await _register_device(client, h, f"ZK-{uuid.uuid4().hex[:6]}")
    key_headers = {"X-Device-Key": dev["api_key"]}

    # heartbeat marks the device online
    hb = await client.post(
        f"{API}/gateway/heartbeat", json={"firmware_version": "1.2.3"}, headers=key_headers
    )
    assert hb.status_code == 200, hb.text
    refreshed = (await client.get(f"{API}/devices/{dev['id']}", headers=h)).json()
    assert refreshed["online"] is True
    assert refreshed["firmware_version"] == "1.2.3"

    batch = {
        "events": [
            {
                "idempotency_key": "evt-1",
                "external_user_id": "ADM001",
                "direction": "in",
                "device_timestamp": "2026-06-04T07:30:00Z",
            },
            {
                "idempotency_key": "evt-2",
                "external_user_id": "ADM002",
                "direction": "in",
                "device_timestamp": "2026-06-04T07:31:00Z",
            },
        ]
    }
    r1 = await client.post(f"{API}/gateway/events", json=batch, headers=key_headers)
    assert r1.json() == {"accepted": 2, "duplicates": 0}

    # replay the same batch (offline buffer resend) -> all duplicates, no new rows
    r2 = await client.post(f"{API}/gateway/events", json=batch, headers=key_headers)
    assert r2.json() == {"accepted": 0, "duplicates": 2}

    # in-batch duplicate is also deduped
    r3 = await client.post(
        f"{API}/gateway/events",
        json={
            "events": [
                {
                    "idempotency_key": "evt-3",
                    "external_user_id": "A",
                    "device_timestamp": "2026-06-04T08:00:00Z",
                },
                {
                    "idempotency_key": "evt-3",
                    "external_user_id": "A",
                    "device_timestamp": "2026-06-04T08:00:00Z",
                },
            ]
        },
        headers=key_headers,
    )
    assert r3.json() == {"accepted": 1, "duplicates": 1}


async def test_revoked_device_rejected(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    dev = await _register_device(client, h, f"ZK-{uuid.uuid4().hex[:6]}")
    key_headers = {"X-Device-Key": dev["api_key"]}

    assert (await client.post(f"{API}/devices/{dev['id']}/revoke", headers=h)).status_code == 200
    hb = await client.post(f"{API}/gateway/heartbeat", json={}, headers=key_headers)
    assert hb.status_code == 403


async def test_bad_device_key_rejected(client, superadmin_creds):
    # well-formed but unknown key
    r = await client.post(
        f"{API}/gateway/heartbeat", json={}, headers={"X-Device-Key": "bogus.secret"}
    )
    assert r.status_code == 401
    # malformed key
    r = await client.post(f"{API}/gateway/heartbeat", json={}, headers={"X-Device-Key": "nope"})
    assert r.status_code == 401


async def test_rotate_key_invalidates_old(client, superadmin_creds):
    token, sub = await _setup_school_admin(client, await _su_token(client, superadmin_creds))
    h = _h(token, sub)
    dev = await _register_device(client, h, f"ZK-{uuid.uuid4().hex[:6]}")
    old_key = dev["api_key"]

    rotated = (await client.post(f"{API}/devices/{dev['id']}/rotate-key", headers=h)).json()
    new_key = rotated["api_key"]
    assert new_key != old_key

    assert (
        await client.post(f"{API}/gateway/heartbeat", json={}, headers={"X-Device-Key": old_key})
    ).status_code == 401
    assert (
        await client.post(f"{API}/gateway/heartbeat", json={}, headers={"X-Device-Key": new_key})
    ).status_code == 200


async def test_device_serial_globally_unique(client, superadmin_creds):
    su = await _su_token(client, superadmin_creds)
    tok_a, sub_a = await _setup_school_admin(client, su)
    tok_b, sub_b = await _setup_school_admin(client, su)
    serial = f"ZK-{uuid.uuid4().hex[:6]}"
    await _register_device(client, _h(tok_a, sub_a), serial)
    # same physical serial cannot be registered to another school
    r = await client.post(
        f"{API}/devices", json={"serial_number": serial}, headers=_h(tok_b, sub_b)
    )
    assert r.status_code == 409
