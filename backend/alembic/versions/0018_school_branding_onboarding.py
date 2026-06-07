"""school branding, onboarding state, and keycloak client binding

Adds white-label branding fields (logo, colors, contact) and a stepped
onboarding state machine to the schools table, plus a keycloak_client_id
that links each school to its Keycloak PKCE client.

Revision ID: 0018
Revises: 0017
Create Date: 2026-06-07
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- Branding ---
    op.add_column("schools", sa.Column("logo_url", sa.String(512), nullable=True))
    op.add_column("schools", sa.Column("favicon_url", sa.String(512), nullable=True))
    op.add_column(
        "schools",
        sa.Column("primary_color", sa.String(7), nullable=False, server_default="#4f46e5"),
    )
    op.add_column(
        "schools",
        sa.Column("secondary_color", sa.String(7), nullable=False, server_default="#818cf8"),
    )
    op.add_column("schools", sa.Column("tagline", sa.String(255), nullable=True))
    op.add_column("schools", sa.Column("support_email", sa.String(320), nullable=True))
    op.add_column("schools", sa.Column("support_phone", sa.String(20), nullable=True))
    op.add_column("schools", sa.Column("website", sa.String(255), nullable=True))
    op.add_column("schools", sa.Column("address", sa.Text(), nullable=True))
    op.add_column(
        "schools",
        sa.Column("country", sa.String(2), nullable=False, server_default="KE"),
    )
    op.add_column(
        "schools",
        sa.Column("currency", sa.String(3), nullable=False, server_default="KES"),
    )

    # --- Onboarding state machine ---
    # Values: created → profile_complete → subscribed → devices_assigned → active
    op.add_column(
        "schools",
        sa.Column("onboarding_step", sa.String(50), nullable=False, server_default="created"),
    )
    op.add_column("schools", sa.Column("onboarded_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "schools",
        sa.Column(
            "onboarded_by",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    # --- Keycloak binding ---
    op.add_column("schools", sa.Column("keycloak_client_id", sa.String(100), nullable=True))
    op.create_unique_constraint("uq_schools_keycloak_client_id", "schools", ["keycloak_client_id"])

    # Grant runtime role access to the new columns (they live on the existing table)
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE ON schools TO app_runtime;
            END IF;
        END$$;
        """
    )


def downgrade() -> None:
    op.drop_constraint("uq_schools_keycloak_client_id", "schools", type_="unique")
    op.drop_column("schools", "keycloak_client_id")
    op.drop_column("schools", "onboarded_by")
    op.drop_column("schools", "onboarded_at")
    op.drop_column("schools", "onboarding_step")
    op.drop_column("schools", "currency")
    op.drop_column("schools", "country")
    op.drop_column("schools", "address")
    op.drop_column("schools", "website")
    op.drop_column("schools", "support_phone")
    op.drop_column("schools", "support_email")
    op.drop_column("schools", "tagline")
    op.drop_column("schools", "secondary_color")
    op.drop_column("schools", "primary_color")
    op.drop_column("schools", "favicon_url")
    op.drop_column("schools", "logo_url")
