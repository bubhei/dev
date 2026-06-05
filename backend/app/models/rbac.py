"""RBAC: roles, the dynamic permission catalog, and their mapping.

Per PRD §3.2, permissions are dynamic, database-driven, and assignable per role.
Permissions are a global catalog. Roles are either **global system templates**
(``school_id IS NULL`` — super_admin, school_admin, teacher, …, shared by all
schools) or **per-school custom roles** (``school_id`` set), which a school's
admins create and tailor. Each role's permissions are editable at runtime via
the ``role_permissions`` association.
"""

import uuid

from sqlalchemy import Column, ForeignKey, Index, String, Table
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import TimestampMixin, UUIDPKMixin

role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column(
        "role_id", UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "permission_id",
        UUID(as_uuid=True),
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

# A school's "allowed permissions" pool (the super-admin guardrail). When a
# school has NO rows here it is unrestricted; otherwise its roles may only use
# permissions listed here. Only the super admin edits this set.
school_permissions = Table(
    "school_permissions",
    Base.metadata,
    Column(
        "school_id",
        UUID(as_uuid=True),
        ForeignKey("schools.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "permission_id",
        UUID(as_uuid=True),
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Permission(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "permissions"

    # e.g. "students:read", "attendance:edit", "devices:manage"
    code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)


class Role(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "roles"
    __table_args__ = (
        # Global (system) role slugs are unique; per-school custom slugs are
        # unique within their school. Two partial indexes enforce both.
        Index("uq_roles_global_slug", "slug", unique=True, postgresql_where="school_id IS NULL"),
        Index(
            "uq_roles_school_slug",
            "school_id",
            "slug",
            unique=True,
            postgresql_where="school_id IS NOT NULL",
        ),
    )

    # NULL => global system template (shared by all schools). Set => a school's
    # own custom role.
    school_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("schools.id", ondelete="CASCADE"), nullable=True, index=True
    )
    slug: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # System roles ship with the platform and cannot be edited or deleted in-app.
    is_system: Mapped[bool] = mapped_column(default=True, nullable=False)

    permissions: Mapped[list[Permission]] = relationship(
        secondary=role_permissions, lazy="selectin"
    )

    @property
    def permission_codes(self) -> set[str]:
        return {p.code for p in self.permissions}
