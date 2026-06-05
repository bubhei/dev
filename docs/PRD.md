# Product Requirements Document (PRD) — v2

**Biometric School Attendance & Guardian Notification SaaS Platform**

> **v2 changelog (high level):** Resolved infra/NFR contradictions (single VPS vs. 99.9%/horizontal scale), specified the device & biometric layer (matching location, offline sync, key management), added missing modules (payments/M‑Pesa, school calendar, absence engine, manual override, consent gate), completed the data model, clarified controller/processor + ODPC obligations, and added product‑process sections (personas, open questions, out‑of‑scope, RTO/RPO). New or substantially changed sections are tagged **[NEW]** or **[CHANGED]**.

---

## 1. Product Overview

### Product Name
BioAttend SaaS (working title)

### Product Vision
A secure, scalable, cloud‑based biometric attendance platform for schools that automates student reporting, departure tracking, guardian notifications, attendance reporting, and device management across multiple schools.

The system will support:
- fingerprint attendance
- multi‑school management
- dynamic attendance schedules
- SMS/email notifications
- RBAC
- subscription management
- encrypted biometric handling
- real‑time attendance monitoring

### 1.1 Personas [NEW]
| Persona | Goal | Primary surfaces |
|---|---|---|
| **Super Admin** (platform operator) | Onboard/suspend schools, manage subscriptions & devices, platform health | Admin console |
| **School Admin** | Set up school, import students, assign devices, manage staff & consent | School dashboard |
| **Principal** | Oversight, school‑level reports | Dashboard (read + approve) |
| **Teacher / Attendance Officer** | Monitor live attendance, manual overrides, mark excused | Dashboard, mobile browser |
| **Viewer** | Read‑only reporting | Dashboard |
| **Guardian** | Receive notifications (SMS/email). *Portal = future scope.* | SMS/email only (MVP) |

---

## 2. Goals & Objectives

### Primary Goals
- Eliminate manual attendance processes
- Improve student accountability
- Notify guardians automatically
- Provide real‑time attendance visibility
- Support many schools from one platform
- Create a scalable SaaS platform

### Secondary Goals
- Reduce attendance fraud
- Improve reporting efficiency
- Enable future integrations
- Provide enterprise‑grade auditability

### 2.1 Out of Scope (MVP) [NEW]
- Native mobile apps, WhatsApp, face recognition, RFID, ERP/fee integrations, AI insights (see §11).
- Guardian self‑service portal (guardians are notification recipients only in MVP).
- On‑prem / self‑hosted deployments.
- Payroll/staff attendance (system tracks **students**; staff consent is handled where staff are also enrolled).

---

## 3. Functional Requirements

### 3.1 Multi‑Tenant Architecture [CHANGED]

**Requirements**
- Support unlimited schools
- Isolate school data securely
- Super admin manages all schools
- Schools operate independently
- Support school subdomains (`school1.platform.com`, `school2.platform.com`)

**Tenancy isolation strategy (decision required — recommended default in bold):**
- **Shared database, shared schema, `tenant_id` (school_id) on every tenant‑scoped row, enforced with PostgreSQL Row‑Level Security (RLS).** ← recommended for cost/operability at MVP and scale.
- Alternatives considered: schema‑per‑tenant (heavier migrations), database‑per‑tenant (best isolation, highest ops cost). Document the choice; it drives every query and migration.
- Tenant resolution: subdomain → `school_id`, injected into request context and into the RLS session variable. No query may run without a tenant context except explicit super‑admin cross‑tenant operations (which are audited — see §10).

**Features**
- school onboarding (see §3.12 onboarding flow)
- school activation/deactivation
- subscription expiry handling
- device allocation per school

### 3.2 Authentication & Security [CHANGED]

**Authentication Methods**
- Email/password
- Google SSO, Microsoft SSO (Authlib)
- JWT access tokens + refresh tokens (rotating; refresh tokens persisted & revocable — see `sessions` table)
- TOTP‑based 2FA (PyOTP)

**Token handling [NEW]**
- Short‑lived access tokens; rotating refresh tokens with reuse detection.
- Refresh token stored httpOnly/secure where the client is a browser; XSS hardening because tokens are bearer credentials.

**Security Requirements**
- HTTPS enforced (TLS 1.2+)
- Password hashing using Argon2id
- AES‑256 encryption for biometric templates (see §3.5 / §15.8 for key management)
- Secure session management; configurable session expiration
- CSRF protection, security headers (CSP, HSTS, X‑Frame‑Options, etc.)
- Rate limiting + IP throttling (stricter limits on `/auth/*` and biometric endpoints)
- Account lockout / backoff on repeated auth failures [NEW]
- Audit logging
- Device trust validation (see §3.6 for the realistic device‑auth model)

**Authorization — RBAC**
Roles: Super Admin, School Admin, Principal, Teacher, Attendance Officer, Viewer.
Permissions must be **dynamic, database‑driven, assignable per role**, and **seeded via migration** (default role→permission map shipped and versioned). [CHANGED]

### 3.3 Student Management

**Features:** registration, bulk CSV import, profile management, status tracking, class assignment, guardian assignment.

**Student Fields:** admission number, full name, gender, class, stream, NEMIS number, status, photo, fingerprint templates.

**Bulk CSV import [NEW]:** schema validation, per‑row error reporting, dedupe on (school_id, admission_number) and NEMIS number, partial‑success handling, and **async processing** for large files (Celery job + downloadable error report).

**Data‑minimization note [NEW]:** each non‑essential field (NEMIS, photo, gender, stream) must carry a documented justification (see §15.4). Photo storage: object storage (S3/MinIO), encrypted at rest, access via signed short‑lived URLs.

### 3.4 Guardian Management [CHANGED]

**Features:** multiple guardians per student, configurable primary guardian, SMS recipient prioritization.

**Data model note:** guardian↔student is **many‑to‑many** (a student has several guardians; a guardian may have several students) — modeled via a junction table with role/priority.

**Guardian Fields:** name, phone number (**stored E.164‑normalized, Kenya‑aware validation**), email, relationship, preferred notification method, consent status (see §15.3).

### 3.5 Fingerprint Enrollment [CHANGED]

**Requirements:** multiple fingerprints per student, device‑side enrollment, enrollment audit logs, secure template encryption.

**Restrictions:** raw fingerprint images MUST NEVER be stored; only encrypted biometric templates may be stored.

**Matching location decision (REQUIRED) [NEW]:**
- **On‑device matching (recommended for ZKTeco):** the reader performs 1:N matching against templates held on the device. Implications: per‑device template **capacity limits** (~3k–10k), proprietary template format (vendor lock‑in), and templates must be **pushed to devices in usable form**. Server stores the encrypted master copy; devices hold a working copy. Physical‑security and device‑revocation controls compensate.
- Alternative (server‑side matching): devices send captures to a server matching SDK. Conflicts with "never store raw images" and adds licensing/compute cost. Documented but not default.

**Consent gate [NEW]:** enrollment of a student is **blocked** unless that student's guardian consent status = `Granted` (see §15.3). Enrollment attempts against non‑consented students are rejected and audited.

**Key management [NEW]:** envelope encryption — per‑tenant Data Encryption Key (DEK) wrapped by a Key Encryption Key (KEK) in a KMS/secret manager; documented rotation procedure. No single global key for all templates.

### 3.6 Device Management [CHANGED]

**Supported Devices — Primary:** ZKTeco fingerprint readers.

**Features:** register unlimited devices, assign to schools, assign to gates/**locations** (modeled as a `locations` table), monitor online/offline status, heartbeat monitoring, sync logs, device revocation.

**Device authentication (realistic model) [NEW]:** ZKTeco push/ADMS speaks plain HTTP with a comm key and cannot present JWT/mTLS. Therefore:
- Devices terminate at a **Device Gateway** that authenticates each device by **per‑device API key + IP allowlist**, rate‑limits, and validates payloads.
- Gateway re‑signs/normalizes events before they enter the core API. "Device trust validation" = gateway‑enforced, not device‑enforced.

**Offline & sync [NEW] (promoted from a risk line to a core requirement):**
- Devices buffer events when offline; gateway accepts **idempotent** batched uploads (idempotency key per event) so retried/buffered batches never create duplicate logs — this is also the mechanism for **duplicate‑scan prevention**.
- Out‑of‑order and delayed timestamps handled; late‑arriving events reconciled against the correct session window.

**Clock/time [NEW]:** define source of truth (server‑authoritative recommended; devices NTP‑synced). Record both device timestamp and server receipt time. All timestamps stored UTC; displayed in school timezone.

**Device Metadata:** serial number, firmware version, IP address, status, assigned school, assigned location.

### 3.7 Attendance Engine [CHANGED]

**Requirements:** dynamic attendance session management. Admins can create reporting sessions, departure sessions, and custom attendance windows.

**School calendar (REQUIRED) [NEW]:** model `academic_years`, `terms`, and `holidays`/non‑school days. Attendance windows and the absence engine are evaluated **only on school days** so absence sweeps don't fire on weekends/holidays/breaks.

**Attendance Rules:** configurable late threshold, configurable absence cutoff, duplicate‑scan prevention (via idempotent ingestion, §3.6), configurable grace periods.

**Absence determination engine (REQUIRED) [NEW]:** absence is the *absence* of an event. A scheduled job (Celery beat) runs after each reporting window closes on a school day and marks non‑scanners `Absent`, then enqueues notifications. Departure‑without‑arrival and arrival‑without‑departure are flagged.

**Manual override (REQUIRED) [NEW]:** teachers/attendance officers can manually mark/correct attendance (device down, sensor failure, worn/injured prints — a real ZKTeco failure rate). All overrides are reason‑coded and audited (§10).

**Attendance Event Data:** student, device, timestamp(s), session, attendance status, late status, source (`device` | `manual`).

**Attendance Status Types:** Present, Late, Absent, Excused. ("Excused" is set via manual override with a reason; defines who may set it via permissions.)

### 3.8 Notification System [CHANGED]

**Notification Types:** SMS, Email.

**Notification Triggers:** student arrival, student departure, late arrival, absence detection.

**Latency policy [NEW]:** arrival/departure notifications are **near‑real‑time** (target < 60s where the device is online); absence and digest notifications use the batched pipeline. (Resolves the prior "real‑time" vs. "batch every 5 min" contradiction.)

**SMS Processing:** queue‑based with retry handling and delivery‑status tracking via the **Africa's Talking delivery‑receipt (DLR) callback webhook** (inbound endpoint required). [CHANGED]

**Operational SMS requirements [NEW]:** Kenyan **sender‑ID registration/approval**, STOP/opt‑out handling, per‑message length/concatenation cost accounting, and localization (English/Swahili templates).

**Email deliverability [NEW]:** SPF/DKIM/DMARC configured; transactional vs. bulk separation.

**Premium Features:** multiple‑guardian notifications (gated by subscription plan — see §3.11).

### 3.9 Reporting System [CHANGED]

**Report Types:** daily attendance, late student, absence, device activity, attendance trend, school summary.

**Export Formats:** PDF, CSV, Excel.

**Distribution:** direct download (small reports) and **async generation for large/range reports** (Celery job → file in object storage → signed download link / scheduled email). Large reports must not run synchronously inside the request path (would violate the <300ms API target). [CHANGED]

### 3.10 Audit Logging

**Track:** logins, attendance edits, fingerprint registration, permission changes, report generation, device activity, **data exports**, **deletions**, **super‑admin cross‑tenant access**.

**Audit Data:** actor, action, timestamp, IP address, **device**, entity affected. Audit logs are append‑only/immutable (§15.10).

### 3.11 Subscription Management [CHANGED]

**Billing Model:** yearly subscriptions, organized into **plans/tiers** (`plans` table). A plan defines: student cap, device limit, SMS quota/bundle, and premium‑feature flags (e.g., multi‑guardian notifications). [NEW]

**Payments (REQUIRED module) [NEW]:** integrate **M‑Pesa (Safaricom Daraja / STK push)** and card; generate invoices/receipts; handle failed payment → grace period → suspension. Map subscription state → feature gating and school access.

**Features:** subscription tracking, device limits, SMS quota tracking & enforcement, automated expiry reminders, school suspension handling.

### 3.12 Onboarding Flow [NEW]
1. Super Admin creates the school + initial School Admin invite.
2. School Admin completes profile, uploads privacy policy/consent forms (§15.16), designates a data‑protection contact.
3. Subscription/plan selected & paid (§3.11).
4. Devices provisioned (API keys issued, IP allowlist set, assigned to locations).
5. Students imported (CSV, §3.3); guardians linked; consent collected.
6. Enrollment begins (gated by consent, §3.5).

---

## 4. Non‑Functional Requirements

### 4.1 Scalability
Target: thousands of schools, millions of attendance records, concurrent device connections, horizontal scaling.
Strategy: stateless backend services, queue‑based processing, async APIs, Redis caching, PostgreSQL indexing (esp. on attendance query paths), Dockerized services.

### 4.2 Maintainability
Modular/domain‑driven structure, typed APIs, automated testing, CI/CD, linting, clear docs. Standards: OpenAPI docs, typed FE/BE contracts, centralized logging.

**Testing [NEW]:** unit/integration/e2e; coverage targets defined per module; **synthetic/fake biometric fixtures** (never real templates in test/CI).

### 4.3 Security
Encrypted biometric templates, encrypted backups, RBAC enforcement, secure device authentication (§3.6), SQL‑injection protection (parameterized/ORM), XSS protection, audit trails, security headers, secret management.
**Compliance:** GDPR principles + **Kenya Data Protection Act, 2019** (see §15).

### 4.4 Performance
- API response < 300 ms average (excludes async report/export jobs)
- attendance sync < 5 s
- dashboard load < 2 s
- notification queue processing < 5 min (absence/digest); arrival/departure < 60 s (§3.8)

### 4.5 Availability & DR [CHANGED]
- **MVP (single VPS):** realistic target ~99% with documented maintenance windows. *Do not promise 99.9% on a single node.*
- **Scale tier (multi‑node):** 99.9% uptime via horizontal scaling + managed Postgres + load balancing.
- Automated, encrypted backups; **RTO ≤ 4h, RPO ≤ 15 min** (point‑in‑time recovery). [NEW — set real numbers]

> **Resolved contradiction:** the original "Namecheap VPS initially" cannot deliver 99.9% + horizontal scaling. Phasing the availability target by infra tier removes the conflict. The scale targets in §4.1 assume the scale‑tier infra, not the MVP VPS.

### 4.6 Responsiveness & UI
Fully responsive (desktop/tablet/mobile browsers). Modern SaaS look, **WCAG 2.1 AA** accessibility [CHANGED], dark/light mode, responsive dashboards.
**Real‑time monitoring transport [NEW]:** WebSocket or SSE for the live dashboard (the original stack implied polling only).
**i18n [NEW]:** English + Swahili for UI and SMS templates.

---

## 5. Recommended Technology Stack [CHANGED]

**Frontend:** React, TypeScript, Zustand, TanStack Query, TailwindCSS, ShadCN UI, React Hook Form, Zod.
**Backend:** Python, FastAPI, SQLAlchemy, Alembic.
**Database:** PostgreSQL (RLS for tenancy, §3.1).
**Queue & Caching:** Redis, Celery (+ Celery beat for scheduled absence/expiry jobs).
**Object storage [NEW]:** S3‑compatible (e.g., MinIO/S3) for photos, report exports, backups.
**Realtime [NEW]:** WebSocket/SSE layer for live dashboard.
**Infrastructure:** Docker, Docker Compose, Nginx.
**Auth:** Authlib, PyOTP.
**Notifications:** Africa's Talking SMS API (+ DLR webhook), SMTP email provider.
**Payments [NEW]:** Safaricom Daraja (M‑Pesa) + card gateway.
**Secrets/KMS [NEW]:** secret manager + KMS for envelope encryption (§3.5).
**Observability [NEW]:** Prometheus + Grafana + Alertmanager; Sentry (errors); Loki/ELK (log aggregation — names the "centralized logging" tool).
**Hosting:** Namecheap VPS initially; clear migration path to managed/multi‑node for the scale tier.

---

## 6. System Architecture [CHANGED]

```
Fingerprint Devices
   ↓ (buffered, idempotent, per-device API key + IP allowlist)
Device Gateway Service  ──►  validates/normalizes/dedupes
   ↓
FastAPI Backend (RLS-scoped)
   ↓                         ↘
PostgreSQL Database          Object Storage (photos, exports, backups)
   ↓
Redis Queue ──► Celery Workers (notifications, absence sweep, reports, expiry)
   ↓                         ↘
Notification Workers         Realtime (WS/SSE) ──► Live Dashboard
   ↓
SMS / Email Providers  ◄── DLR callback webhook ──► Backend
```

---

## 7. API Design Requirements [CHANGED]

**Standards:** RESTful, OpenAPI docs, versioned endpoints (`/api/v1/students`, `/api/v1/attendance`).
**Conventions [NEW]:** cursor/offset pagination, filtering/sorting, **idempotency keys** on attendance ingestion, consistent error envelope.
**Security:** JWT authorization, role‑based access, rate limiting (stricter on auth/biometric).
**Webhooks [NEW]:** inbound endpoints for SMS DLR and M‑Pesa payment callbacks.
**Biometric endpoints [NEW]:** templates are NEVER returned by any API (§15.2).

---

## 8. Database Design Principles [CHANGED]

**Requirements:** tenant isolation (RLS), indexed attendance queries, soft deletes, audit support, UUID primary keys.

**Core Tables (completed list):**
```
schools
subscriptions
plans                     [NEW]
payments / invoices       [NEW]
users
roles
permissions
role_permissions          [NEW - seeded map]
sessions / refresh_tokens [NEW]
students
classes / streams         [NEW]
guardians
student_guardians         [NEW - M:N junction]
consents                  [NEW - compliance MUST, §15.3]
fingerprints
devices
locations / gates         [NEW]
academic_years / terms / holidays   [NEW - calendar]
attendance_sessions
attendance_logs
notifications
sms_batches
sms_usage / quota         [NEW]
audit_logs
```

---

## 9. DevOps & Deployment [CHANGED]
Containerized deployment, CI/CD pipelines, environment isolation, automated **encrypted** backups, centralized logging.
**Tools:** GitHub Actions, Docker, Nginx, Prometheus, Grafana, **Alertmanager, Sentry, Loki/ELK** [NEW]. Defined SLOs + alerting rules. Backup access restricted and audited (§15.13).

---

## 10. MVP Scope [CHANGED]
**Phase 1:** authentication, school management, student management, fingerprint integration, **device gateway + offline sync**, attendance tracking (incl. **calendar, absence engine, manual override**), SMS notifications, **consent capture/gate**, reports, RBAC, audit logs, **subscription + M‑Pesa payments**.

---

## 11. Future Scope
Mobile apps, WhatsApp notifications, face recognition, RFID, ERP/fee integrations, analytics dashboards, AI attendance insights, **guardian self‑service portal** [NEW].

---

## 12. Success Metrics
**Operational:** attendance processing speed, notification delivery success rate, device uptime, API latency.
**Business:** schools onboarded, active devices, SMS delivery rate, subscription renewals.

---

## 13. Risks & Mitigation [CHANGED]
| Risk | Mitigation |
|---|---|
| Device incompatibility | Standardize on ZKTeco (accept vendor lock‑in; document it) |
| Internet downtime | Device‑side buffering + idempotent sync (§3.6) |
| SMS delays | Queue retries + DLR tracking |
| Biometric security concerns | AES‑256 + envelope encryption/KMS (§3.5) |
| Multi‑tenant data leakage | RLS + tenant‑context enforcement (§3.1) |
| Scale bottlenecks | Async queues + horizontal scaling (scale tier) |
| **Template lock‑in / device capacity** [NEW] | On‑device capacity planning; export/migration runbook |
| **Single‑VPS availability gap** [NEW] | Phased availability targets; documented migration path |
| **Failed fingerprint reads** [NEW] | Manual override workflow (§3.7) |

---

## 14. Final Engineering Principles
Prioritize: scalability, maintainability, security, responsiveness, modularity, observability, fault tolerance, developer experience, clean architecture, future extensibility.

---

## 15. Kenya Data Protection & Privacy Compliance

Compliance with the **Data Protection Act, 2019** and ODPC regulations is mandatory.

### 15.0 Controller / Processor & ODPC Registration [NEW]
- **Schools are data controllers; the platform operator is a data processor.** A **Data Processing Agreement (DPA)** must be executed with each school.
- The platform operator (and likely each school) must assess **mandatory registration with the Office of the Data Protection Commissioner** given biometric/sensitive data processing. Treat as a launch blocker until confirmed.

### 15.1 Legal Compliance Objective
Protect student/guardian data, minimize collection, secure biometric info, ensure lawful processing of sensitive data, provide auditability. Design via Privacy by Design, Security by Design, Least Privilege.

### 15.2 Sensitive Personal Data Handling
Biometric data = sensitive personal data. The system MUST: encrypt templates at rest and in transit, restrict biometric access to authorized roles, audit biometric operations, prevent export of raw biometric data. The system MUST NEVER: store raw fingerprint images, expose templates through APIs, allow unauthorized downloads.

### 15.3 Consent & Lawful Processing [CHANGED]
Schools MUST obtain guardian/parent consent (and staff consent where applicable) **before** enrollment. The platform provides consent tracking records, enrollment timestamps, and consent status (`Pending` / `Granted` / `Revoked`) via the `consents` table. **Enrollment is technically gated on `Granted` (§3.5).** Children's data receives heightened protection (no profiling; guardian‑only consent). [NEW]

### 15.4 Data Minimization
Collect only what attendance needs. Do NOT collect religion, medical history, or unnecessary demographics unless legally justified. Each retained field carries a documented justification (§3.3).

### 15.5 Data Retention Policy
Configurable retention. Defaults: attendance logs 7y, audit logs 7y, inactive biometric templates deleted after a configurable inactivity period. Support automated archival, secure deletion, retention scheduling.

### 15.6 Right to Access & Rectification
Authorized admins can view/correct student records and update guardian info. All modifications logged, timestamped, attributable.

### 15.7 Right to Erasure
Support student deactivation, secure biometric deletion (incl. **removal from devices** for on‑device storage) [NEW], guardian data deletion — subject to school policy and legal retention. Deletions audited and require elevated permissions.

### 15.8 Data Security Requirements
TLS 1.2+ everywhere; AES‑256 at rest. **Key management: envelope encryption with per‑tenant DEKs wrapped by a KMS‑held KEK; documented rotation** [NEW]. Secrets never hardcoded or committed; use env vars + secret managers.

### 15.9 Access Control
RBAC, tenant isolation, least privilege, session expiration, MFA/2FA. High‑risk actions require reauthentication + audit logging.

### 15.10 Audit & Monitoring
Immutable audit logs for logins, biometric registration, attendance edits, permission changes, data exports, report generation, **deletions, super‑admin cross‑tenant access**. Include timestamp, user, IP, device, action.

### 15.11 Cross‑Border Data Handling
If hosted outside Kenya, schools MUST be informed and hosting location disclosed. Support regional hosting flexibility.

### 15.12 Incident Response [CHANGED]
Support breach detection, centralized logging, investigation, backup restoration, automated suspicious‑activity alerts. **Breach notification: notify ODPC (and affected data subjects where required) within 72 hours** of becoming aware [NEW].

### 15.13 Backup & Recovery
Backups encrypted, automated, point‑in‑time. Backup access restricted and audited.

### 15.14 Third‑Party Integrations
SMS/email/cloud/**payment** providers must meet security standards; schools informed of processors and data‑sharing scope.

### 15.15 Compliance Features for Schools
Consent export reports, data access reports, audit export tools, retention management dashboard.

### 15.16 Recommended Legal/Operational Requirements
Before deployment, schools provide privacy policies + biometric consent forms and designate a data‑protection contact. Operational policies: password rotation, admin onboarding, user access reviews.

### 15.17 Engineering Compliance Principles
Secure coding, dependency vulnerability scanning, regular patching, pen testing before production. Tools: Snyk, Dependabot, OWASP dependency checks.

### 15.18 Compliance Architecture Principle
Each school controls only its own data; super‑admin access is auditable; biometric access highly restricted; exports permission‑controlled.

> **Final Compliance Requirement:** Compliance with the Data Protection Act, 2019 is NOT optional. Security, privacy, and biometric protection MUST be core architectural requirements from day one — not added later.

---

## 16. Open Questions / Decisions Required [NEW]
1. **Biometric matching location** — on‑device (recommended) vs. server‑side? (§3.5)
2. **Tenancy** — confirm shared‑schema + RLS vs. schema/DB‑per‑tenant. (§3.1)
3. **ODPC registration** — confirm operator/school registration obligations before launch. (§15.0)
4. **Plan definitions** — exact tiers, caps, SMS bundles, pricing. (§3.11)
5. **MVP availability target** — accept ~99% on single VPS, or start on managed multi‑node? (§4.5)
6. **Staff attendance** — students only, or staff too? (affects consent scope)
7. **KMS choice** — which secret manager/KMS for envelope encryption? (§15.8)
