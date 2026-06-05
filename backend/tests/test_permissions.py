"""Unit tests for the RBAC catalog."""

from app.core.permissions import PERMISSIONS, ROLE_PERMISSIONS, ROLES, SUPER_ADMIN, permissions_for


def test_super_admin_has_all_permissions():
    assert permissions_for(SUPER_ADMIN) == set(PERMISSIONS)


def test_role_permissions_reference_known_codes():
    for slug, codes in ROLE_PERMISSIONS.items():
        unknown = codes - set(PERMISSIONS)
        assert not unknown, f"role '{slug}' references unknown permissions: {unknown}"


def test_every_role_has_a_display_name():
    for slug in {SUPER_ADMIN, *ROLE_PERMISSIONS}:
        assert slug in ROLES


def test_viewer_is_read_only():
    assert all(code.endswith(":read") for code in permissions_for("viewer"))


def test_unknown_role_has_no_permissions():
    assert permissions_for("nope") == set()
