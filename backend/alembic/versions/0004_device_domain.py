"""device domain: locations, devices, device_events

Revision ID: 0004
Revises: 0003
Create Date: 2026-06-04
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
RUNTIME_ROLE = "app_runtime"
_TENANT_TABLES = ["locations", "devices", "device_events"]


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
        "locations",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column(
            "kind",
            sa.Enum("gate", "building", "other", name="location_kind"),
            nullable=False,
            server_default="gate",
        ),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("school_id", "name", name="uq_locations_school_name"),
    )
    op.create_index("ix_locations_school_id", "locations", ["school_id"])

    op.create_table(
        "devices",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("serial_number", sa.String(100), nullable=False),
        sa.Column("name", sa.String(120), nullable=False, server_default=""),
        sa.Column("firmware_version", sa.String(50), nullable=False, server_default=""),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column(
            "location_id", UUID, sa.ForeignKey("locations.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column(
            "status",
            sa.Enum("active", "revoked", name="device_status"),
            nullable=False,
            server_default="active",
        ),
        sa.Column("api_key_id", sa.String(64), nullable=False),
        sa.Column("api_key_hash", sa.String(255), nullable=False),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("online", sa.Boolean(), nullable=False, server_default=sa.false()),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_devices_school_id", "devices", ["school_id"])
    op.create_index("ix_devices_location_id", "devices", ["location_id"])
    op.create_index("uq_devices_api_key_id", "devices", ["api_key_id"], unique=True)
    op.create_index(
        "uq_devices_serial",
        "devices",
        ["serial_number"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "device_events",
        sa.Column("id", UUID, primary_key=True),
        _school_fk(),
        sa.Column("device_id", UUID, sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("external_user_id", sa.String(80), nullable=False),
        sa.Column("direction", sa.Enum("in", "out", name="scan_direction"), nullable=True),
        sa.Column("device_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed", sa.Boolean(), nullable=False, server_default=sa.false()),
        _ts("created_at"),
        _ts("updated_at"),
        sa.UniqueConstraint("device_id", "idempotency_key", name="uq_device_event_idempotency"),
    )
    op.create_index("ix_device_events_school_id", "device_events", ["school_id"])
    op.create_index("ix_device_events_device_id", "device_events", ["device_id"])
    op.create_index("ix_device_events_processed", "device_events", ["processed"])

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
    op.drop_table("device_events")
    op.drop_table("devices")
    op.drop_table("locations")
    for enum_name in ("scan_direction", "device_status", "location_kind"):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
