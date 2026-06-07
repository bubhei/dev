"""Add school_levels lookup table and level_id FK on schools

Revision ID: 0022
Revises: 0021
Create Date: 2026-06-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "school_levels",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    # Seed the four default levels
    op.execute(
        """
        INSERT INTO school_levels (name, description) VALUES
          ('Primary',      'Primary school (Grade 1–6)'),
          ('Junior School','Junior school / CBC Grade 7–9'),
          ('Secondary',    'Secondary school (Form 1–4)'),
          ('TVET',         'Technical and Vocational Education and Training')
        """
    )

    op.add_column(
        "schools",
        sa.Column("level_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_schools_level_id",
        "schools",
        "school_levels",
        ["level_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_schools_level_id", "schools", type_="foreignkey")
    op.drop_column("schools", "level_id")
    op.drop_table("school_levels")
