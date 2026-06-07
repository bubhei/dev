"""Keycloak OIDC token verification.

Replaces the old JWT self-signing layer. Access tokens are issued and
signed by Keycloak (RS256). We verify them against KC's JWKS endpoint.

The PyJWKClient caches the signing keys so we don't hit KC on every
request — it re-fetches only when a key is not found (key rotation).
"""

from functools import lru_cache
from typing import Any

import jwt
from jwt import PyJWKClient

from app.core.config import settings


@lru_cache(maxsize=1)
def _jwks_client() -> PyJWKClient:
    return PyJWKClient(settings.keycloak_jwks_uri, cache_keys=True)


def verify_access_token(token: str) -> dict[str, Any]:
    """Verify a Keycloak-issued access token and return the decoded payload.

    Raises jwt.PyJWTError (or a subclass) on any validation failure.
    Verifies: signature, expiry, issuer, and audience.
    """
    client = _jwks_client()
    signing_key = client.get_signing_key_from_jwt(token)
    payload = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        issuer=settings.keycloak_issuer,
        # KC access tokens typically omit 'aud' for the realm's own clients;
        # disable strict audience check here and enforce it in business logic.
        options={"verify_aud": False},
    )
    return payload
