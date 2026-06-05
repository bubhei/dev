"""User model.

A user belongs to exactly one school, except platform super admins whose
``school_id`` is NULL. Tenant scoping is enforced by RLS (see the RLS
migration); the ``school_id``/NULL split is what lets a super admin live on the
platform host while school users are isolated per subdomain.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TimestampMixin, UUIDPKMixin
from app.models.rbac import Role

SUPER_ADMIN_SLUG = "super_admin"


class User(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "users"

    # NULL => platform super admin (no tenant). Otherwise the owning school.
    school_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("schools.id", ondelete="CASCADE"), nullable=True, index=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Set when an admin issues a temporary password; forces a change at next login.
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Updated (throttled) on each authenticated request — drives the "online" view.
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # 2FA (TOTP). Secret is stored encrypted at rest in production (PRD §15.2);
    # foundation stores the base32 secret directly — flagged for hardening.
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    role: Mapped[Role] = relationship(lazy="selectin")

    @property
    def is_super_admin(self) -> bool:
        return self.role is not None and self.role.slug == SUPER_ADMIN_SLUG

    @property
    def permission_codes(self) -> set[str]:
        return self.role.permission_codes if self.role else set()
