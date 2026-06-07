"""Login/logout audit sessions.

Keycloak owns the auth session state. This table is an append-only audit
trail of login and logout events for forensics and compliance (PRD §10).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin, UUIDPKMixin


class Session(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # KC session ID — used to correlate with KC audit events.
    keycloak_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    user_agent: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    ip_address: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    # Set when the session ends; null means still active (or ended outside our tracking).
    logout_reason: Mapped[str | None] = mapped_column(
        String(50), nullable=True
        # Values: 'user' | 'admin_force' | 'expired'
    )
