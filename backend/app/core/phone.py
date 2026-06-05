"""Kenya-aware phone normalization to E.164 (PRD §3.4).

Kept dependency-free for the foundation. If/when other regions are onboarded,
swap this for the ``phonenumbers`` library behind the same ``normalize_msisdn``
signature — call sites won't change.

Kenyan mobile numbers are +2547XXXXXXXX or +2541XXXXXXXX (Safaricom/Airtel/
Telkom 07.. and the newer 01.. ranges).
"""

import re

_KE_E164 = re.compile(r"^\+254(7\d{8}|1\d{8})$")


class InvalidPhoneError(ValueError):
    pass


def normalize_msisdn(raw: str, default_region: str = "KE") -> str:
    """Return a normalized E.164 number, or raise ``InvalidPhoneError``.

    Accepts the common local forms: ``07XXXXXXXX``, ``01XXXXXXXX``,
    ``2547XXXXXXXX``, ``+2547XXXXXXXX``, and bare ``7XXXXXXXX``.
    """
    if not raw:
        raise InvalidPhoneError("phone is required")

    # Keep a single leading + and digits only.
    s = raw.strip().replace(" ", "").replace("-", "")
    plus = s.startswith("+")
    digits = re.sub(r"\D", "", s)

    if default_region != "KE":
        # Foundation only implements Kenya; reject rather than guess.
        raise InvalidPhoneError(f"unsupported region: {default_region}")

    if plus:
        candidate = "+" + digits
    elif digits.startswith("254"):
        candidate = "+" + digits
    elif digits.startswith("0") and len(digits) == 10:
        candidate = "+254" + digits[1:]
    elif len(digits) == 9 and digits[0] in ("7", "1"):
        candidate = "+254" + digits
    else:
        candidate = "+" + digits

    if not _KE_E164.match(candidate):
        raise InvalidPhoneError(f"not a valid Kenyan mobile number: {raw!r}")
    return candidate
