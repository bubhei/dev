#!/usr/bin/env python3
"""Delete a school's Keycloak client (called on school deletion or hard off-boarding).

Usage:
    python delete_school_client.py --subdomain greenfield
"""

import argparse
import os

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


def find_client_uuid(base_url: str, realm: str, token: str, client_id: str) -> str | None:
    headers = {"Authorization": f"Bearer {token}"}
    resp = httpx.get(
        f"{base_url}/admin/realms/{realm}/clients",
        headers=headers,
        params={"clientId": client_id, "search": "true"},
    )
    resp.raise_for_status()
    clients = resp.json()
    return clients[0]["id"] if clients else None


def delete_client(base_url: str, realm: str, token: str, client_uuid: str) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    resp = httpx.delete(
        f"{base_url}/admin/realms/{realm}/clients/{client_uuid}",
        headers=headers,
    )
    resp.raise_for_status()


def main() -> None:
    parser = argparse.ArgumentParser(description="Delete a school's KC client")
    parser.add_argument("--subdomain", required=True)
    parser.add_argument("--kc-url", default=os.getenv("KEYCLOAK_URL", "http://localhost:8080"))
    parser.add_argument("--kc-realm", default="bioattend")
    parser.add_argument("--kc-admin-user", default=os.getenv("KC_ADMIN_USER", "admin"))
    parser.add_argument("--kc-admin-pass", default=os.getenv("KC_ADMIN_PASSWORD", "admin"))
    args = parser.parse_args()

    token = get_admin_token(args.kc_url, args.kc_admin_user, args.kc_admin_pass)

    uuid_ = find_client_uuid(args.kc_url, args.kc_realm, token, args.subdomain)
    if uuid_ is None:
        print(f"Client '{args.subdomain}' not found — nothing to delete.")
        return

    delete_client(args.kc_url, args.kc_realm, token, uuid_)
    print(f"Deleted KC client '{args.subdomain}' ({uuid_})")


if __name__ == "__main__":
    main()
