-- Creates the restricted runtime role the API connects as.
--
-- It is NOSUPERUSER + NOBYPASSRLS and is NOT the table owner, so every query it
-- runs is subject to Row-Level Security. Migrations and seeding use the owner
-- role (POSTGRES_USER), which bypasses RLS. This split is what enforces tenant
-- isolation at the database layer (PRD §3.1, §15.18).
--
-- Runs once, on first database initialization, via docker-entrypoint-initdb.d.
-- Keep the role name + password in sync with APP_DB_USER / APP_DB_PASSWORD.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN
        CREATE ROLE app_runtime LOGIN PASSWORD 'app_runtime'
            NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
END$$;

GRANT USAGE ON SCHEMA public TO app_runtime;

-- Auto-grant CRUD on tables/sequences the owner creates later (migrations).
ALTER DEFAULT PRIVILEGES FOR ROLE bioattend IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE bioattend IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO app_runtime;
