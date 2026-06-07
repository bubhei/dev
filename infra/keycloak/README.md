# BioAttend — Keycloak Infrastructure

Keycloak provides all authentication for the BioAttend SaaS platform.

## Architecture

- **Single realm**: `bioattend`
- **One public client per school**: `client_id = <school_subdomain>` (PKCE, SPA)
- **Platform admin client**: `bioattend-platform` (super-admin login)
- **Realm roles**: `super_admin`, `school_admin`, `principal`, `teacher`, `viewer`
- **Custom claims** (via `bioattend` client scope): `school_id`, `role_slug`

## Running (Docker Compose)

Keycloak is defined in the root `docker-compose.yml`:

```bash
docker compose up keycloak
# Admin console: http://localhost:8080  (admin / <KC_ADMIN_PASSWORD from .env>)
```

On first boot, the `bioattend-realm.json` is auto-imported.

## Per-School Client Creation

When a super admin onboards a school, the backend (`app/services/keycloak_admin.py`)
calls the KC Admin REST API to:

1. Create a public PKCE client (`client_id = subdomain`)
2. Create the first School Admin user
3. Assign the `school_admin` realm role
4. Send the invite / set-password email

You can also do this manually:

```bash
python infra/keycloak/scripts/create_school_client.py \
  --subdomain greenfield \
  --school-name "Greenfield Academy" \
  --school-id <uuid-from-db> \
  --admin-email admin@greenfield.ac.ke \
  --admin-name "Jane Doe"
```

## Themes

`infra/keycloak/themes/bioattend/` — custom login theme.

The theme inherits from the default Keycloak theme and overrides colors using
CSS variables. Per-client branding (logo, primary color) is passed by the
frontend as query parameters when redirecting to the KC login URL.

## Configuration Variables (.env)

```
KEYCLOAK_URL=http://localhost:8080
KEYCLOAK_REALM=bioattend
KEYCLOAK_PLATFORM_CLIENT_ID=bioattend-platform
KC_ADMIN_USER=admin
KC_ADMIN_PASSWORD=change-me-kc-admin
```
