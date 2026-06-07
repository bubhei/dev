"""User model.

A user belongs to exactly one school, except platform super admins whose
school_id is NULL. Credentials are fully managed by Keycloak; this table
stores identity (email, full_name, role, school) and maps back to the
KC user via keycloak_id (= KC user's 'sub' claim).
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
    full_name: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Keycloak user ID (sub claim). Used to look up this row after token verification.
    # Nullable until an existing user is linked during migration / first KC login.
    keycloak_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True, unique=True, index=True
    )

    role: Mapped[Role] = relationship(lazy="selectin")

    @property
    def is_super_admin(self) -> bool:
        return self.role is not None and self.role.slug == SUPER_ADMIN_SLUG

    @property
    def permission_codes(self) -> set[str]:
        return self.role.permission_codes if self.role else set()
