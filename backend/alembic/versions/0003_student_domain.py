"""student domain: classes, streams, students, guardians, links, consents

Revision ID: 0003
Revises: 0002
Create Date: 2026-06-04
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
RUNTIME_ROLE = "app_runtime"

# Tenant tables whose school_id is NOT NULL get the standard isolation policy.
_TENANT_TABLES = ["classes", "streams", "students", "guardians", "student_guardians", "consents"]


def _ts(col: str) -> sa.Column:
    return sa.Column(col, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def _school_fk() -> sa.Column:
    return sa.Column(
        "school_id", UUID, sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )


def _create_policy_sql(table: str) -> str:
    # A single statement: asyncpg rejects multiple commands per execute().
    return f"""
    CREATE POLICY {table}_tenant_isolation ON {table}
    USING (
        current_setting('app.is_superuser', true) = 'on'
        OR school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
    )
    WITH CHECK (
        current_setting('app.is_superuser', true) = 'on'
        OR school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
    )
    """


def upgrade() -> None:
    op.create_table(
        "classes",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("name", sa.String(100), nullable=False),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("school_id", "name", name="uq_classes_school_name"),
    )
    op.create_index("ix_classes_school_id", "classes", ["school_id"])

    op.create_table(
        "streams",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("class_id", UUID, sa.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(50), nullable=False),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("class_id", "name", name="uq_streams_class_name"),
    )
    op.create_index("ix_streams_school_id", "streams", ["school_id"])
    op.create_index("ix_streams_class_id", "streams", ["class_id"])

    op.create_table(
        "students",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("admission_number", sa.String(50), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("gender", sa.Enum("male", "female", "other", name="gender"), nullable=True),
        sa.Column("nemis_number", sa.String(50), nullable=True),
        sa.Column(
            "status",
            sa.Enum("active", "inactive", "transferred", "graduated", name="student_status"),
            nullable=False,
            server_default="active",
        ),
        sa.Column("photo_url", sa.String(512), nullable=True),
        sa.Column("class_id", UUID, sa.ForeignKey("classes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("stream_id", UUID, sa.ForeignKey("streams.id", ondelete="SET NULL"), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_students_school_id", "students", ["school_id"])
    op.create_index("ix_students_class_id", "students", ["class_id"])
    op.create_index("ix_students_stream_id", "students", ["stream_id"])
    op.create_index("ix_students_full_name", "students", ["full_name"])
    op.create_index(
        "uq_students_school_admission",
        "students",
        ["school_id", "admission_number"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "guardians",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("email", sa.String(320), nullable=True),
        sa.Column("relationship", sa.String(50), nullable=False, server_default=""),
        sa.Column(
            "preferred_method",
            sa.Enum("sms", "email", "both", name="notify_method"),
            nullable=False,
            server_default="sms",
        ),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_guardians_school_id", "guardians", ["school_id"])
    op.create_index(
        "uq_guardians_school_phone",
        "guardians",
        ["school_id", "phone"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "student_guardians",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("student_id", UUID, sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "guardian_id", UUID, sa.ForeignKey("guardians.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
        _ts("created_at"),
        _ts("updated_at"),
        sa.UniqueConstraint("student_id", "guardian_id", name="uq_student_guardian"),
    )
    op.create_index("ix_student_guardians_school_id", "student_guardians", ["school_id"])
    op.create_index("ix_student_guardians_student_id", "student_guardians", ["student_id"])
    op.create_index("ix_student_guardians_guardian_id", "student_guardians", ["guardian_id"])

    op.create_table(
        "consents",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("student_id", UUID, sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "granted", "revoked", name="consent_status"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("granted_by", sa.String(255), nullable=False, server_default=""),
        sa.Column("status_changed_at", sa.DateTime(timezone=True), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
        sa.UniqueConstraint("student_id", name="uq_consents_student"),
    )
    op.create_index("ix_consents_school_id", "consents", ["school_id"])
    op.create_index("ix_consents_student_id", "consents", ["student_id"])

    # Runtime-role grants (idempotent; default privileges also cover these).
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{RUNTIME_ROLE}') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {RUNTIME_ROLE};
            END IF;
        END$$;
        """
    )

    for table in _TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(_create_policy_sql(table))


def downgrade() -> None:
    for table in reversed(_TENANT_TABLES):
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table};")
    op.drop_table("consents")
    op.drop_table("student_guardians")
    op.drop_table("guardians")
    op.drop_table("students")
    op.drop_table("streams")
    op.drop_table("classes")
    for enum_name in ("consent_status", "notify_method", "student_status", "gender"):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
