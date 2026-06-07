#!/usr/bin/env python3
"""Create a Keycloak client + first admin user for a newly onboarded school.

Usage:
    python create_school_client.py \\
        --subdomain greenfield \\
        --school-name "Greenfield Academy" \\
        --admin-email admin@greenfield.ac.ke \\
        --admin-name "Jane Doe" \\
        --frontend-url https://greenfield.platform.com

Called by the onboarding service (app/services/keycloak_admin.py) via the
KC Admin REST API. Can also be run manually for bootstrapping.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import httpx


def get_admin_token(base_url: str, admin_user: str, admin_pass: str) -> str:
    resp = httpx.post(
        f"{base_url}/realms/master/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": admin_user,
            "password": admin_pass,
        },
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def create_client(
    base_url: str,
    realm: str,
    token: str,
    subdomain: str,
    school_name: str,
    frontend_url: str,
) -> str:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    template_path = Path(__file__).parent.parent / "config" / "client-template.json"
    template = json.loads(template_path.read_text())

    redirect_uris = [f"{frontend_url}/*", "http://localhost:5173/*"]
    web_origins = [frontend_url, "http://localhost:5173"]

    payload = {
        **template,
        "clientId": subdomain,
        "name": school_name,
        "description": f"BioAttend client for school: {school_name}",
        "redirectUris": redirect_uris,
        "webOrigins": web_origins,
    }
    # Remove template-only keys
    payload.pop("_comment", None)

    resp = httpx.post(
        f"{base_url}/admin/realms/{realm}/clients",
        headers=headers,
        json=payload,
    )
    resp.raise_for_status()
    # KC returns the new client ID in the Location header
    location = resp.headers.get("Location", "")
    client_uuid = location.rstrip("/").split("/")[-1]
    return client_uuid


def create_user(
    base_url: str,
    realm: str,
    token: str,
    email: str,
    full_name: str,
    school_id: str,
    role_slug: str,
) -> str:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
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
    resp = httpx.post(
        f"{base_url}/admin/realms/{realm}/users",
        headers=headers,
        json=payload,
    )
    resp.raise_for_status()
    location = resp.headers.get("Location", "")
    user_uuid = location.rstrip("/").split("/")[-1]
    return user_uuid


def assign_realm_role(
    base_url: str, realm: str, token: str, user_id: str, role_name: str
) -> None:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    # Fetch the role representation
    resp = httpx.get(
        f"{base_url}/admin/realms/{realm}/roles/{role_name}",
        headers=headers,
    )
    resp.raise_for_status()
    role = resp.json()
    # Assign to user
    resp2 = httpx.post(
        f"{base_url}/admin/realms/{realm}/users/{user_id}/role-mappings/realm",
        headers=headers,
        json=[role],
    )
    resp2.raise_for_status()


def send_invite_email(
    base_url: str, realm: str, token: str, user_id: str, client_id: str, redirect_uri: str
) -> None:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    resp = httpx.put(
        f"{base_url}/admin/realms/{realm}/users/{user_id}/execute-actions-email",
        headers=headers,
        params={"client_id": client_id, "redirect_uri": redirect_uri},
        json=["UPDATE_PASSWORD", "VERIFY_EMAIL"],
    )
    resp.raise_for_status()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create KC client + school admin user")
    parser.add_argument("--subdomain", required=True)
    parser.add_argument("--school-name", required=True)
    parser.add_argument("--school-id", required=True)
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--admin-name", required=True)
    parser.add_argument("--frontend-url", default="http://localhost:5173")
    parser.add_argument("--kc-url", default=os.getenv("KEYCLOAK_URL", "http://localhost:8080"))
    parser.add_argument("--kc-realm", default="bioattend")
    parser.add_argument("--kc-admin-user", default=os.getenv("KC_ADMIN_USER", "admin"))
    parser.add_argument("--kc-admin-pass", default=os.getenv("KC_ADMIN_PASSWORD", "admin"))
    args = parser.parse_args()

    token = get_admin_token(args.kc_url, args.kc_admin_user, args.kc_admin_pass)

    print(f"Creating KC client for subdomain '{args.subdomain}'...")
    client_uuid = create_client(
        args.kc_url, args.kc_realm, token,
        args.subdomain, args.school_name, args.frontend_url,
    )
    print(f"  Client UUID: {client_uuid}")

    print(f"Creating school admin user '{args.admin_email}'...")
    user_uuid = create_user(
        args.kc_url, args.kc_realm, token,
        args.admin_email, args.admin_name, args.school_id, "school_admin",
    )
    print(f"  User UUID: {user_uuid}")

    print("Assigning 'school_admin' realm role...")
    assign_realm_role(args.kc_url, args.kc_realm, token, user_uuid, "school_admin")

    print("Sending invitation email...")
    send_invite_email(
        args.kc_url, args.kc_realm, token, user_uuid,
        args.subdomain, f"{args.frontend_url}/callback",
    )

    print(json.dumps({
        "kc_client_id": args.subdomain,
        "kc_client_uuid": client_uuid,
        "kc_user_id": user_uuid,
    }))


if __name__ == "__main__":
    main()
