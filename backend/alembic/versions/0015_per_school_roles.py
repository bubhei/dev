"""per-school roles: add roles.school_id

Roles become either global system templates (school_id NULL) or per-school
custom roles. Slug uniqueness is split into two partial unique indexes.

Revision ID: 0015
Revises: 0014
Create Date: 2026-06-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "roles",
        sa.Column(
            "school_id",
            UUID(as_uuid=True),
            sa.ForeignKey("schools.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.create_index("ix_roles_school_id", "roles", ["school_id"])
    # Replace the single global unique slug with two scoped partial uniques.
    op.drop_constraint("uq_roles_slug", "roles", type_="unique")
    op.create_index(
        "uq_roles_global_slug",
        "roles",
        ["slug"],
        unique=True,
        postgresql_where=sa.text("school_id IS NULL"),
    )
    op.create_index(
        "uq_roles_school_slug",
        "roles",
        ["school_id", "slug"],
        unique=True,
        postgresql_where=sa.text("school_id IS NOT NULL"),
    )
    # Grant the runtime role write access so school admins can manage roles.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON roles TO app_runtime;
                GRANT SELECT, INSERT, UPDATE, DELETE ON role_permissions TO app_runtime;
            END IF;
        END$$;
        """
    )


def downgrade() -> None:
    op.drop_index("uq_roles_school_slug", table_name="roles")
    op.drop_index("uq_roles_global_slug", table_name="roles")
    op.create_unique_constraint("uq_roles_slug", "roles", ["slug"])
    op.drop_index("ix_roles_school_id", table_name="roles")
    op.drop_column("roles", "school_id")
