"""Keycloak Admin REST API wrapper.

Used by the onboarding service to create per-school KC clients and users.
All calls are async (httpx.AsyncClient).
"""

from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

_REALM = settings.KEYCLOAK_REALM


async def _admin_token() -> str:
    """Obtain a short-lived admin token from the master realm."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            settings.keycloak_admin_token_url,
            data={
                "grant_type": "password",
                "client_id": "admin-cli",
                "username": settings.KC_ADMIN_USER,
                "password": settings.KC_ADMIN_PASSWORD,
            },
        )
        resp.raise_for_status()
        return resp.json()["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


async def create_school_client(
    subdomain: str,
    school_name: str,
    frontend_url: str,
) -> str:
    """Create a public PKCE client for a school. Returns the KC client UUID."""
    token = await _admin_token()
    redirect_uris = [f"{frontend_url}/*", "http://localhost:5173/*"]
    web_origins = [frontend_url, "http://localhost:5173"]

    payload = {
        "clientId": subdomain,
        "name": school_name,
        "description": f"BioAttend client for school: {school_name}",
        "enabled": True,
        "publicClient": True,
        "standardFlowEnabled": True,
        "directAccessGrantsEnabled": False,
        "attributes": {"pkce.code.challenge.method": "S256"},
        "redirectUris": redirect_uris,
        "webOrigins": web_origins,
        "defaultClientScopes": ["email", "profile", "roles", "bioattend"],
        "optionalClientScopes": [],
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.keycloak_admin_base_url}/clients",
            headers=_headers(token),
            json=payload,
        )
        if resp.status_code == 409:
            # Client already exists — look up and return its UUID.
            r = await client.get(
                f"{settings.keycloak_admin_base_url}/clients",
                headers=_headers(token),
                params={"clientId": subdomain},
            )
            r.raise_for_status()
            return r.json()[0]["id"]
        resp.raise_for_status()
    location = resp.headers.get("Location", "")
    return location.rstrip("/").split("/")[-1]


async def delete_school_client(subdomain: str) -> None:
    """Delete a school's KC client. No-op if the client doesn't exist."""
    token = await _admin_token()
    async with httpx.AsyncClient() as client:
        # Resolve UUID from client_id
        r = await client.get(
            f"{settings.keycloak_admin_base_url}/clients",
            headers=_headers(token),
            params={"clientId": subdomain, "search": "true"},
        )
        r.raise_for_status()
        clients = r.json()
        if not clients:
            logger.warning("KC client '%s' not found — nothing to delete", subdomain)
            return
        uuid_ = clients[0]["id"]
        d = await client.delete(
            f"{settings.keycloak_admin_base_url}/clients/{uuid_}",
            headers=_headers(token),
        )
        d.raise_for_status()


async def create_user(
    email: str,
    full_name: str,
    school_id: str,
    role_slug: str,
) -> str:
    """Create a KC user and return the KC user UUID (sub)."""
    token = await _admin_token()
    parts = full_name.strip().split(" ", 1)
    payload = {
        "username": email,
        "email": email,
        "firstName": parts[0],
        "lastName": parts[1] if len(parts) > 1 else "",
        "enabled": True,
        "emailVerified": False,
        "attributes": {
            "school_id": [school_id],
            "role_slug": [role_slug],
        },
        "requiredActions": ["UPDATE_PASSWORD", "VERIFY_EMAIL"],
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.keycloak_admin_base_url}/users",
            headers=_headers(token),
            json=payload,
        )
        resp.raise_for_status()
    location = resp.headers.get("Location", "")
    return location.rstrip("/").split("/")[-1]


async def assign_realm_role(kc_user_id: str, role_name: str) -> None:
    """Assign a realm-level role to a KC user."""
    token = await _admin_token()
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{settings.keycloak_admin_base_url}/roles/{role_name}",
            headers=_headers(token),
        )
        r.raise_for_status()
        role = r.json()

        r2 = await client.post(
            f"{settings.keycloak_admin_base_url}/users/{kc_user_id}/role-mappings/realm",
            headers=_headers(token),
            json=[role],
        )
        r2.raise_for_status()


async def send_invite_email(kc_user_id: str, client_id: str, redirect_uri: str) -> None:
    """Trigger UPDATE_PASSWORD + VERIFY_EMAIL required-action emails."""
    token = await _admin_token()
    async with httpx.AsyncClient() as client:
        resp = await client.put(
            f"{settings.keycloak_admin_base_url}/users/{kc_user_id}/execute-actions-email",
            headers=_headers(token),
            params={"client_id": client_id, "redirect_uri": redirect_uri},
            json=["UPDATE_PASSWORD", "VERIFY_EMAIL"],
        )
        resp.raise_for_status()


async def disable_user(kc_user_id: str) -> None:
    """Disable a KC user (e.g. on school suspension)."""
    token = await _admin_token()
    async with httpx.AsyncClient() as client:
        resp = await client.put(
            f"{settings.keycloak_admin_base_url}/users/{kc_user_id}",
            headers=_headers(token),
            json={"enabled": False},
        )
        resp.raise_for_status()


async def enable_user(kc_user_id: str) -> None:
    """Re-enable a KC user."""
    token = await _admin_token()
    async with httpx.AsyncClient() as client:
        resp = await client.put(
            f"{settings.keycloak_admin_base_url}/users/{kc_user_id}",
            headers=_headers(token),
            json={"enabled": True},
        )
        resp.raise_for_status()


async def update_user_school_attribute(kc_user_id: str, school_id: str) -> None:
    """Update the school_id custom attribute on an existing KC user."""
    token = await _admin_token()
    async with httpx.AsyncClient() as client:
        resp = await client.put(
            f"{settings.keycloak_admin_base_url}/users/{kc_user_id}",
            headers=_headers(token),
            json={"attributes": {"school_id": [school_id]}},
        )
        resp.raise_for_status()
