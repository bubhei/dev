"""Unit tests for security primitives (no DB required)."""

import base64
import os

import jwt
import pytest

from app.core import security


def test_password_hash_roundtrip():
    hashed = security.hash_password("s3cret-pass")
    assert hashed != "s3cret-pass"
    assert security.verify_password("s3cret-pass", hashed)
    assert not security.verify_password("wrong", hashed)


def test_access_token_roundtrip():
    token = security.create_access_token("user-123")
    payload = security.decode_token(token, expected_type="access")
    assert payload["sub"] == "user-123"
    assert payload["typ"] == "access"


def test_token_type_is_enforced():
    access = security.create_access_token("user-123")
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_token(access, expected_type="refresh")


def test_refresh_token_has_jti():
    token, jti = security.create_refresh_token("user-123")
    payload = security.decode_token(token, expected_type="refresh")
    assert payload["jti"] == jti


def test_totp_verify():
    import pyotp

    secret = security.generate_totp_secret()
    code = pyotp.TOTP(secret).now()
    assert security.verify_totp(secret, code)
    assert not security.verify_totp(secret, "000000")


def test_biometric_encryption_roundtrip(monkeypatch):
    key = base64.b64encode(os.urandom(32)).decode()
    monkeypatch.setattr(security.settings, "BIOMETRIC_KEK", key)
    blob = security.encrypt_biometric_template(b"fake-template-bytes")
    assert blob != "fake-template-bytes"
    assert security.decrypt_biometric_template(blob) == b"fake-template-bytes"
