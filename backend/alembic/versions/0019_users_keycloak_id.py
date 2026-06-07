"""users: add keycloak_id, remove local credential columns

Keycloak now owns all credentials. The users table retains identity (email,
full_name, role, school) but delegates authentication entirely to Keycloak.
keycloak_id is the KC user's sub (UUID string) used to look up the DB user
after token verification.

Revision ID: 0019
Revises: 0018
Create Date: 2026-06-07
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Add keycloak_id (nullable during migration; tighten after back-fill if needed)
    op.add_column("users", sa.Column("keycloak_id", sa.String(36), nullable=True))
    op.create_unique_constraint("uq_users_keycloak_id", "users", ["keycloak_id"])
    op.create_index("ix_users_keycloak_id", "users", ["keycloak_id"])

    # Remove credential columns — Keycloak owns these now
    op.drop_column("users", "hashed_password")
    op.drop_column("users", "totp_secret")
    op.drop_column("users", "totp_enabled")
    op.drop_column("users", "must_change_password")

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE ON users TO app_runtime;
            END IF;
        END$$;
        """
    )


def downgrade() -> None:
    op.drop_index("ix_users_keycloak_id", table_name="users")
    op.drop_constraint("uq_users_keycloak_id", "users", type_="unique")
    op.drop_column("users", "keycloak_id")

    # Restore columns with placeholder defaults
    op.add_column(
        "users",
        sa.Column("hashed_password", sa.String(255), nullable=False, server_default="MIGRATED"),
    )
    op.add_column("users", sa.Column("totp_secret", sa.String(64), nullable=True))
    op.add_column(
        "users",
        sa.Column("totp_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "users",
        sa.Column(
            "must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
