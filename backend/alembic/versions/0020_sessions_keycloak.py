"""sessions: simplify from JWT-rotation store to Keycloak audit log

KC manages session state; this table is now an append-only login/logout
audit trail. We keep user_id, ip_address, user_agent for forensics and
add keycloak_session_id + logout_reason.

Revision ID: 0020
Revises: 0019
Create Date: 2026-06-07
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Drop JWT-specific columns
    op.drop_constraint("uq_sessions_jti", "sessions", type_="unique")
    op.drop_index("ix_sessions_jti", table_name="sessions")
    op.drop_column("sessions", "jti")
    op.drop_column("sessions", "revoked")
    op.drop_column("sessions", "expires_at")

    # Add KC audit columns
    op.add_column(
        "sessions", sa.Column("keycloak_session_id", sa.String(36), nullable=True)
    )
    op.add_column(
        "sessions",
        sa.Column("logout_reason", sa.String(50), nullable=True),
        # Values: 'user' | 'admin_force' | 'expired' | null (still active)
    )


def downgrade() -> None:
    op.drop_column("sessions", "logout_reason")
    op.drop_column("sessions", "keycloak_session_id")

    op.add_column(
        "sessions",
        sa.Column("jti", sa.String(36), nullable=False, server_default="legacy"),
    )
    op.add_column(
        "sessions",
        sa.Column("revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "sessions",
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_unique_constraint("uq_sessions_jti", "sessions", ["jti"])
    op.create_index("ix_sessions_jti", "sessions", ["jti"])
