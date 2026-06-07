#!/usr/bin/env bash
set -euo pipefail

echo "Running database migrations..."
alembic upgrade head

echo "Seeding RBAC and bootstrap super admin..."
python -m app.scripts.seed_rbac

echo "Starting API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
