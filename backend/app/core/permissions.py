"""The permission catalog and default role -> permission mapping.

This is the *seed* for the dynamic, DB-driven RBAC (PRD §3.2). After seeding,
admins may change role_permissions at runtime; re-running the seed is additive
and idempotent (it never removes admin customizations).
"""

# code -> human description
PERMISSIONS: dict[str, str] = {
    # platform / tenant administration
    "schools:read": "View schools",
    "schools:manage": "Create, update, activate/deactivate schools (platform)",
    "subscriptions:read": "View subscriptions",
    "subscriptions:manage": "Manage subscriptions and billing (platform)",
    # identity & access
    "users:read": "View users",
    "users:manage": "Create and manage users",
    "roles:read": "View roles and permissions",
    "roles:manage": "Assign permissions to roles",
    # students & guardians
    "students:read": "View students",
    "students:manage": "Create and manage students",
    "guardians:read": "View guardians",
    "guardians:manage": "Create and manage guardians",
    # biometric & devices
    "biometric:enroll": "Enroll student fingerprints",
    "biometric:manage": "Manage biometric templates",
    "devices:read": "View devices",
    "devices:manage": "Register and manage devices",
    # attendance
    "attendance:read": "View attendance",
    "attendance:edit": "Create/correct attendance and set excused",
    # notifications
    "notifications:read": "View notifications",
    "notifications:manage": "Dispatch and manage notifications",
    # reporting & audit
    "reports:read": "View reports",
    "reports:generate": "Generate and export reports",
    "audit:read": "View audit logs",
}

SUPER_ADMIN = "super_admin"

# Roles: slug -> display name
ROLES: dict[str, str] = {
    SUPER_ADMIN: "Super Admin",
    "school_admin": "School Admin",
    "principal": "Principal",
    "teacher": "Teacher",
    "attendance_officer": "Attendance Officer",
    "viewer": "Viewer",
}

# The roles seeded as editable copies into every school (super_admin is
# platform-only and never copied).
DEFAULT_SCHOOL_ROLES: dict[str, str] = {k: v for k, v in ROLES.items() if k != SUPER_ADMIN}

# Default permissions per role. super_admin is special-cased to ALL permissions
# (and additionally bypasses RLS), so it is omitted here.
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "school_admin": {
        "schools:read",
        "subscriptions:read",
        "subscriptions:manage",
        "users:read",
        "users:manage",
        "roles:read",
        "roles:manage",
        "students:read",
        "students:manage",
        "guardians:read",
        "guardians:manage",
        "biometric:enroll",
        "biometric:manage",
        "devices:read",
        "devices:manage",
        "attendance:read",
        "attendance:edit",
        "notifications:read",
        "notifications:manage",
        "reports:read",
        "reports:generate",
        "audit:read",
    },
    "principal": {
        "schools:read",
        "users:read",
        "students:read",
        "guardians:read",
        "devices:read",
        "attendance:read",
        "notifications:read",
        "reports:read",
        "reports:generate",
        "audit:read",
    },
    "teacher": {
        "students:read",
        "attendance:read",
        "attendance:edit",
        "reports:read",
    },
    "attendance_officer": {
        "students:read",
        "biometric:enroll",
        "devices:read",
        "attendance:read",
        "attendance:edit",
        "notifications:read",
        "reports:read",
    },
    "viewer": {
        "students:read",
        "attendance:read",
        "reports:read",
    },
}


def permissions_for(role_slug: str) -> set[str]:
    """All permission codes for a role (super_admin -> everything)."""
    if role_slug == SUPER_ADMIN:
        return set(PERMISSIONS.keys())
    return ROLE_PERMISSIONS.get(role_slug, set())
