"""School (tenant) model — the root of tenant isolation.

Extended for SaaS white-labeling: each school carries its own branding
(logo, colors, contact info) and an onboarding state machine that tracks
progress through the super-admin wizard.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TimestampMixin, UUIDPKMixin


class SchoolLevel(UUIDPKMixin, TimestampMixin, Base):
    """Platform-level lookup: Primary / Junior School / Secondary / TVET etc."""

    __tablename__ = "school_levels"

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SchoolStatus(enum.StrEnum):
    active = "active"
    inactive = "inactive"
    suspended = "suspended"


class OnboardingStep(enum.StrEnum):
    created = "created"
    profile_complete = "profile_complete"
    subscribed = "subscribed"
    devices_assigned = "devices_assigned"
    active = "active"


class School(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "schools"

    # ---- Core identity ----
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    subdomain: Mapped[str] = mapped_column(String(63), nullable=False, unique=True, index=True)
    status: Mapped[SchoolStatus] = mapped_column(
        SAEnum(SchoolStatus, name="school_status"), default=SchoolStatus.active, nullable=False
    )
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Nairobi", nullable=False)

    # ---- White-label branding ----
    logo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    favicon_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(7), default="#4f46e5", nullable=False)
    secondary_color: Mapped[str] = mapped_column(String(7), default="#818cf8", nullable=False)
    tagline: Mapped[str | None] = mapped_column(String(255), nullable=True)
    support_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    support_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    country: Mapped[str] = mapped_column(String(2), default="KE", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KES", nullable=False)

    # ---- Onboarding state machine ----
    # Stored as varchar(50) — no PG enum type; Python enum used for app-level validation.
    onboarding_step: Mapped[OnboardingStep] = mapped_column(
        String(50),
        default=OnboardingStep.created,
        nullable=False,
    )
    onboarded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    onboarded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # ---- Level / category ----
    level_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("school_levels.id", ondelete="SET NULL"),
        nullable=True,
    )
    level: Mapped["SchoolLevel | None"] = relationship("SchoolLevel", lazy="selectin")

    # ---- Keycloak binding ----
    # client_id of this school's KC PKCE client (= subdomain, set at onboarding)
    keycloak_client_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True, unique=True
    )
