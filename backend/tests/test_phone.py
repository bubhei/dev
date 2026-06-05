"""Unit tests for Kenya phone normalization."""

import pytest

from app.core.phone import InvalidPhoneError, normalize_msisdn


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("0712345678", "+254712345678"),
        ("0112345678", "+254112345678"),
        ("+254712345678", "+254712345678"),
        ("254712345678", "+254712345678"),
        ("712345678", "+254712345678"),
        ("0712 345 678", "+254712345678"),
        ("07-12-345-678", "+254712345678"),
    ],
)
def test_valid_numbers(raw, expected):
    assert normalize_msisdn(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "12345", "0812345678", "+1234567890", "070000", "0712345"],
)
def test_invalid_numbers(raw):
    with pytest.raises(InvalidPhoneError):
        normalize_msisdn(raw)


def test_unsupported_region():
    with pytest.raises(InvalidPhoneError):
        normalize_msisdn("0712345678", default_region="US")
