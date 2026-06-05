# BioAttend SaaS

Biometric school attendance & guardian notification platform. See [docs/PRD.md](docs/PRD.md) for the full product spec.

This is a monorepo:

```
bioattend/
├── backend/      FastAPI + PostgreSQL + Redis + Celery
├── frontend/     React + TypeScript (scaffolded later)
├── infra/        deployment / ops config
└── docs/         PRD and design docs
```

## Status

**Phase 1 — backend foundation.** Implemented so far:

- Project scaffold (uv-managed) and Docker Compose (Postgres + Redis + API)
- Config & secrets via environment (`pydantic-settings`)
- Async SQLAlchemy 2.0 + Alembic migrations
- Multi-tenancy: `school_id` on tenant rows + PostgreSQL Row-Level Security
- Auth: email/password (Argon2id), JWT access + rotating refresh tokens, TOTP 2FA
- RBAC: seeded roles & a dynamic, DB-driven permission catalog
- Audit-ready base mixins (UUID PKs, timestamps, soft delete)
- **Student domain**: classes/streams, students (CRUD + paginated/filtered list),
  guardians (E.164 phone normalization) with many-to-many student links,
  biometric consent records (auto-created `pending`, gate-ready per §15.3), and
  bulk CSV student import (validates, dedupes, per-row error report)
- **Device domain + gateway**: locations, devices with per-device **API-key auth**
  (key shown once; Argon2-hashed secret), online/heartbeat tracking, revocation
  and key rotation, globally-unique serials, and a device-facing **gateway** with
  **idempotent** batch event ingestion (offline replay → no duplicate rows, §3.6)
- **Attendance engine** (§3.7): recurring attendance sessions (windows, late
  threshold, active weekdays, direction), school calendar (holidays + weekend
  rule), event processing (`device_events` → present/late logs, timezone-aware,
  duplicate-scan prevention), the **absence sweep** (marks non-scanners absent,
  skips non-school days), **manual override** (excused/correction, attributed),
  and attendance logs + daily summary

- **Notifications** (§3.8): attendance triggers (arrival/late/departure/absence)
  enqueue per-guardian notifications (primary guardian, channel from preferred
  method), a **batch dispatcher** sends them via a pluggable provider (mock by
  default; Africa's Talking/SMTP stubs) grouping SMS into an `SmsBatch`, and an
  authenticated **delivery-receipt webhook** flips status to delivered/failed

- **Reporting** (§3.9): report *runs* (type + format + params) generated from the
  attendance/device data — daily attendance, absence, late, school summary,
  device activity — serialized to **CSV / XLSX / JSON**, stored, and downloadable
  via a streamed endpoint

- **Audit log** (§3.10): an **append-only** trail (DB trigger blocks UPDATE/DELETE)
  capturing actor/ip/user-agent/details, wired into logins, attendance edits,
  report generation + downloads (data export), device register/revoke, and
  consent changes; read endpoint with filters
- **Subscriptions + payments** (§3.11): platform-defined **plans** (limits, SMS
  quota, yearly price), per-school **subscriptions**, and an **M-Pesa (Daraja
  STK-push)** flow behind a provider abstraction (mock default; Daraja stub) — a
  subscribe creates a pending payment + STK push, and an authenticated callback
  webhook completes the payment and activates the subscription
- **Frontend**: React + TypeScript (Vite, Tailwind, TanStack Query, Zustand,
  React Router, RHF + Zod) with an axios client that attaches the bearer token +
  tenant subdomain and transparently refreshes on 401. Pages: login
  (email/password/2FA + subdomain), dashboard, students (search/paginate/create),
  guardians, devices (register with one-time key), attendance (sessions, summary,
  logs, process/sweep, manual override), notifications (list + dispatch), reports
  (generate + download CSV/XLSX/JSON), and billing (plans, subscribe, payments)

- **Background automation** (Celery + Redis): a worker + beat scheduler run the
  periodic jobs — resolve buffered device events (~1 min), dispatch notifications
  (5 min, §3.8), absence sweeps for closed session windows (5 min, §3.7), and
  expire lapsed subscriptions → suspend the school (daily, §3.11). Each job
  iterates schools with the same per-school RLS scoping as the request path. The
  manual Process/Sweep/Dispatch endpoints remain for on-demand use.

Not yet built: PDF export, plan-limit enforcement (device/SMS quotas), real
providers (Africa's Talking, SMTP, Daraja), object storage for report files +
photos, and a KMS for the biometric KEK. See the PRD §10 MVP scope.

## Quick start (Docker)

```bash
cp .env.example .env          # then edit secrets
docker compose up --build     # API on http://localhost:8000
# OpenAPI docs: http://localhost:8000/docs
```

Migrations and RBAC seeding run automatically on API container start (see
`backend/scripts/entrypoint.sh`).

## Local dev (without Docker)

```bash
cd backend
uv sync                       # create venv + install deps
# Postgres & Redis must be running (use `docker compose up db redis`)
uv run alembic upgrade head
uv run python -m app.scripts.seed_rbac
uv run uvicorn app.main:app --reload
```

## Tests

```bash
cd backend
uv run pytest
```

## Frontend (dev)

```bash
cd frontend
cp .env.example .env          # VITE_API_BASE_URL defaults to the local API
npm install
npm run dev                   # http://localhost:5173
```

Log in with the bootstrap super admin (`admin@bioattend.io` / `ChangeMe123!`,
blank subdomain), or a school user with that school's subdomain. The API's
`CORS_ORIGINS` already allows `http://localhost:5173`.
