"""Security primitives: password hashing, JWT, TOTP, and biometric encryption.

Algorithm choices follow the PRD: Argon2id for passwords, AES-256 (envelope)
for biometric templates, TOTP for 2FA. Tokens are signed JWTs with a typed
``typ`` claim so an access token can never be replayed as a refresh token.
"""

import base64
import os
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings

_ph = PasswordHasher()  # Argon2id with sane defaults


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, password)
    except VerifyMismatchError:
        return False


def needs_rehash(hashed: str) -> bool:
    return _ph.check_needs_rehash(hashed)


# Unambiguous alphabet (no O/0, I/l/1) for admin-issued temp passwords.
_TEMP_PW_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"


def generate_temp_password(length: int = 14) -> str:
    """A readable, sufficiently strong one-time password for admin resets."""
    body = "".join(secrets.choice(_TEMP_PW_ALPHABET) for _ in range(length))
    return body + "!9"  # guarantee a symbol + digit for common password policies


# ----------------------------------------------------- reset tokens
def generate_reset_token() -> tuple[str, str]:
    """Return (token, token_hash). Only the hash is stored; the token is emailed."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    """SHA-256 of a high-entropy token (fast, lookup-friendly; not for passwords)."""
    import hashlib

    return hashlib.sha256(token.encode()).hexdigest()


# ----------------------------------------------------- device API keys
# A device key is "{key_id}.{secret}". key_id is stored (indexed) for lookup;
# only an Argon2 hash of the secret is persisted. The full key is shown once.
def generate_device_api_key() -> tuple[str, str, str]:
    """Return (key_id, secret, full_key)."""
    key_id = secrets.token_urlsafe(9)
    secret = secrets.token_urlsafe(32)
    return key_id, secret, f"{key_id}.{secret}"


def split_device_api_key(full_key: str) -> tuple[str, str] | None:
    """Parse "{key_id}.{secret}"; return (key_id, secret) or None if malformed."""
    parts = full_key.split(".", 1)
    if len(parts) != 2 or not parts[0] or not parts[1]:
        return None
    return parts[0], parts[1]


# -------------------------------------------------------------------- JWT
def _create_token(subject: str, token_type: str, expires: timedelta, **extra: Any) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "typ": token_type,
        "iat": now,
        "exp": now + expires,
        "jti": str(uuid.uuid4()),
        **extra,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: str, **extra: Any) -> str:
    return _create_token(
        user_id, "access", timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES), **extra
    )


def create_refresh_token(user_id: str, **extra: Any) -> tuple[str, str]:
    """Return (token, jti). The jti is persisted so the token can be revoked."""
    now = datetime.now(UTC)
    jti = str(uuid.uuid4())
    payload = {
        "sub": user_id,
        "typ": "refresh",
        "iat": now,
        "exp": now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        "jti": jti,
        **extra,
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    """Decode and validate a JWT. Raises ``jwt.PyJWTError`` on any problem."""
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if expected_type and payload.get("typ") != expected_type:
        raise jwt.InvalidTokenError(f"expected {expected_type} token")
    return payload


# ------------------------------------------------------------------- TOTP
def generate_totp_secret() -> str:
    return pyotp.random_base32()


def totp_provisioning_uri(secret: str, account_name: str, issuer: str = "BioAttend") -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=account_name, issuer_name=issuer)


def verify_totp(secret: str, code: str) -> bool:
    return pyotp.TOTP(secret).verify(code, valid_window=1)


# ------------------------------------------- biometric template encryption
# Envelope encryption: the KEK here stands in for a KMS-managed key (PRD §15.8).
# Per-template AES-256-GCM with a random nonce; output is base64(nonce || ct).
def _kek() -> bytes:
    return base64.b64decode(settings.BIOMETRIC_KEK)


def encrypt_biometric_template(plaintext: bytes) -> str:
    aes = AESGCM(_kek())
    nonce = os.urandom(12)
    ct = aes.encrypt(nonce, plaintext, None)
    return base64.b64encode(nonce + ct).decode()


def decrypt_biometric_template(blob: str) -> bytes:
    raw = base64.b64decode(blob)
    nonce, ct = raw[:12], raw[12:]
    return AESGCM(_kek()).decrypt(nonce, ct, None)
