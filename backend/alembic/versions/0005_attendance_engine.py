"""attendance engine: holidays, attendance_sessions, attendance_logs

Revision ID: 0005
Revises: 0004
Create Date: 2026-06-04
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
RUNTIME_ROLE = "app_runtime"
_TENANT_TABLES = ["holidays", "attendance_sessions", "attendance_logs"]


def _ts(col: str) -> sa.Column:
    return sa.Column(col, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def _school_fk() -> sa.Column:
    return sa.Column(
        "school_id", UUID, sa.ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )


def _create_policy_sql(table: str) -> str:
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
        "holidays",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False, server_default=""),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("school_id", "date", name="uq_holidays_school_date"),
    )
    op.create_index("ix_holidays_school_id", "holidays", ["school_id"])
    op.create_index("ix_holidays_date", "holidays", ["date"])

    op.create_table(
        "attendance_sessions",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column(
            "session_type",
            sa.Enum("reporting", "departure", "custom", name="session_type"),
            nullable=False,
        ),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("late_after", sa.Time(), nullable=True),
        # reuse the existing scan_direction enum from the device domain
        sa.Column("direction", postgresql.ENUM(name="scan_direction", create_type=False), nullable=True),
        sa.Column(
            "active_weekdays",
            postgresql.ARRAY(sa.Integer),
            nullable=False,
            server_default=sa.text("'{0,1,2,3,4}'"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("school_id", "name", name="uq_attendance_sessions_school_name"),
    )
    op.create_index("ix_attendance_sessions_school_id", "attendance_sessions", ["school_id"])

    op.create_table(
        "attendance_logs",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("student_id", UUID, sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "session_id",
            UUID,
            sa.ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("present", "late", "absent", "excused", name="attendance_status"),
            nullable=False,
        ),
        sa.Column("check_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "source",
            sa.Enum("device", "manual", "system", name="attendance_source"),
            nullable=False,
            server_default="device",
        ),
        sa.Column(
            "device_event_id", UUID, sa.ForeignKey("device_events.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("recorded_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("note", sa.String(255), nullable=False, server_default=""),
        _ts("created_at"),
        _ts("updated_at"),
        sa.UniqueConstraint("student_id", "session_id", "date", name="uq_attendance_log_unique"),
    )
    op.create_index("ix_attendance_logs_school_id", "attendance_logs", ["school_id"])
    op.create_index("ix_attendance_logs_student_id", "attendance_logs", ["student_id"])
    op.create_index("ix_attendance_logs_session_id", "attendance_logs", ["session_id"])
    op.create_index("ix_attendance_logs_date", "attendance_logs", ["date"])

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
    op.drop_table("attendance_logs")
    op.drop_table("attendance_sessions")
    op.drop_table("holidays")
    for enum_name in ("attendance_source", "attendance_status", "session_type"):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
