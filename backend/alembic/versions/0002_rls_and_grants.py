"""row-level security policies and runtime-role grants

Tenant isolation is enforced here. RLS is ENABLED (not FORCED): the table owner
(used by migrations and the seed script) bypasses policies, while the API's
restricted ``app_runtime`` role — which is neither the owner nor a superuser —
is fully subject to them. That is what makes cross-tenant access impossible
from application code.

Revision ID: 0002
Revises: 0001
Create Date: 2026-06-04
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUNTIME_ROLE = "app_runtime"

# users carries a NULLABLE school_id (platform super admins have NULL), so its
# policy is the richest: superusers see all; on a school host you see that
# school's rows; on the platform host you see school-less (platform) rows.
USERS_POLICY = f"""
CREATE POLICY users_tenant_isolation ON users
USING (
    current_setting('app.is_superuser', true) = 'on'
    OR (
        nullif(current_setting('app.current_school_id', true), '') IS NOT NULL
        AND school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
    )
    OR (
        nullif(current_setting('app.current_school_id', true), '') IS NULL
        AND school_id IS NULL
    )
)
WITH CHECK (
    current_setting('app.is_superuser', true) = 'on'
    OR (
        nullif(current_setting('app.current_school_id', true), '') IS NOT NULL
        AND school_id = nullif(current_setting('app.current_school_id', true), '')::uuid
    )
    OR (
        nullif(current_setting('app.current_school_id', true), '') IS NULL
        AND school_id IS NULL
    )
);
"""


def upgrade() -> None:
    # Grant runtime privileges only if the role exists (Docker init creates it).
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{RUNTIME_ROLE}') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {RUNTIME_ROLE};
                GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {RUNTIME_ROLE};
            END IF;
        END$$;
        """
    )

    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY;")
    op.execute(USERS_POLICY)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS users_tenant_isolation ON users;")
    op.execute("ALTER TABLE users DISABLE ROW LEVEL SECURITY;")
