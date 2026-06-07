"""Application configuration, loaded from the environment.

Two database identities are used (see docs/PRD.md §3.1 tenancy):

* **admin** — the table owner (``POSTGRES_USER``). Used for migrations and the
  RBAC seed. Has full DDL rights.
* **runtime** — a restricted, non-superuser role (``APP_DB_USER``) the API uses
  to serve requests. It is subject to Row-Level Security, so tenant isolation
  is enforced by the database itself, not just application code.

The runtime role is created by ``infra/postgres/init`` on first DB boot.
"""

from functools import lru_cache

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # ---- Application ----
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    PROJECT_NAME: str = "BioAttend"
    API_V1_PREFIX: str = "/api/v1"

    # ---- Security ----
    SECRET_KEY: str = "change-me"
    BIOMETRIC_KEK: str = "change-me-base64-32-byte-key"

    # Base URL of the frontend, used to build links in transactional emails.
    FRONTEND_URL: str = "http://localhost:5173"

    # ---- Keycloak (OIDC) ----
    # External URL — used as the expected `iss` claim in tokens (must match what KC puts in tokens).
    KEYCLOAK_URL: str = "http://localhost:8080"
    # Internal URL — used by the backend to reach KC for JWKS fetching and Admin API.
    # Set to http://keycloak:8080 when running inside Docker Compose.
    KEYCLOAK_INTERNAL_URL: str = ""  # defaults to KEYCLOAK_URL when blank
    KEYCLOAK_REALM: str = "bioattend"
    # Client ID used by the platform admin SPA (super-admin login)
    KEYCLOAK_PLATFORM_CLIENT_ID: str = "bioattend-platform"
    # KC Admin REST API credentials (service account or admin user)
    KC_ADMIN_USER: str = "admin"
    KC_ADMIN_PASSWORD: str = "change-me-kc-admin"

    # ---- Database ----
    POSTGRES_USER: str = "bioattend"  # owner / admin role
    POSTGRES_PASSWORD: str = "bioattend"
    POSTGRES_DB: str = "bioattend"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432

    APP_DB_USER: str = "app_runtime"  # restricted runtime role (RLS-bound)
    APP_DB_PASSWORD: str = "app_runtime"

    # ---- Bootstrap super admin (created by the seed if absent) ----
    SUPERADMIN_EMAIL: str = "admin@bioattend.io"
    # Set this to the KC user ID after first KC login to persist the link.
    SUPERADMIN_KEYCLOAK_ID: str = ""

    # ---- Redis ----
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    # ---- Notifications ----
    NOTIFICATIONS_PROVIDER: str = "mock"  # SMS provider: mock | africastalking
    SMS_SENDER_ID: str = "BIOATTEND"
    # Shared secret the SMS provider must present on delivery-receipt callbacks.
    NOTIFICATIONS_DLR_TOKEN: str = "change-me-dlr-token"

    # Africa's Talking (used when NOTIFICATIONS_PROVIDER=africastalking).
    AFRICASTALKING_USERNAME: str = "sandbox"
    AFRICASTALKING_API_KEY: str = ""
    AFRICASTALKING_SANDBOX: bool = True  # sandbox endpoint vs live

    # ---- Email ----
    EMAIL_PROVIDER: str = "mock"  # mock | smtp
    EMAIL_FROM: str = "noreply@bioattend.io"
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_STARTTLS: bool = True  # STARTTLS on a plaintext port (587)
    SMTP_SSL: bool = False  # implicit TLS (465); mutually exclusive with STARTTLS

    # ---- Payments (M-Pesa Daraja) ----
    MPESA_PROVIDER: str = "mock"  # mock | daraja
    MPESA_CALLBACK_TOKEN: str = "change-me-mpesa-token"
    MPESA_SHORTCODE: str = "174379"
    # Fee (whole KES) a parent pays to enable notifications for an additional
    # (non-primary) guardian, and how long that coverage lasts before renewal.
    GUARDIAN_NOTIFY_FEE_KES: int = 50
    GUARDIAN_NOTIFY_PERIOD_DAYS: int = 365
    # Daraja credentials (used when MPESA_PROVIDER=daraja).
    MPESA_CONSUMER_KEY: str = ""
    MPESA_CONSUMER_SECRET: str = ""
    MPESA_PASSKEY: str = ""
    MPESA_SANDBOX: bool = True  # sandbox endpoint vs production
    MPESA_TRANSACTION_TYPE: str = "CustomerPayBillOnline"  # or CustomerBuyGoodsOnline
    # Public URL Daraja posts the result to; carries the callback token as a query
    # param because Daraja cannot send custom headers.
    MPESA_CALLBACK_URL: str = "http://localhost:8000/api/v1/webhooks/mpesa"

    # ---- CORS ----
    CORS_ORIGINS: str = "http://localhost:5173"

    # ---- Rate limiting (per client IP, fixed 60s window) ----
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH_PER_MIN: int = 20       # stricter on /auth/*
    RATE_LIMIT_GATEWAY_PER_MIN: int = 240   # device heartbeats/events are chatty

    def _dsn(self, user: str, password: str) -> str:
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @computed_field
    @property
    def database_url(self) -> str:
        """Runtime connection (restricted role, subject to RLS)."""
        return self._dsn(self.APP_DB_USER, self.APP_DB_PASSWORD)

    @computed_field
    @property
    def admin_database_url(self) -> str:
        """Admin connection (owner role) for migrations and seeding."""
        return self._dsn(self.POSTGRES_USER, self.POSTGRES_PASSWORD)

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def redis_url(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    @property
    def _kc_internal(self) -> str:
        return self.KEYCLOAK_INTERNAL_URL.rstrip("/") or self.KEYCLOAK_URL.rstrip("/")

    @property
    def keycloak_jwks_uri(self) -> str:
        return f"{self._kc_internal}/realms/{self.KEYCLOAK_REALM}/protocol/openid-connect/certs"

    @property
    def keycloak_issuer(self) -> str:
        return f"{self.KEYCLOAK_URL.rstrip('/')}/realms/{self.KEYCLOAK_REALM}"

    @property
    def keycloak_admin_token_url(self) -> str:
        return f"{self._kc_internal}/realms/master/protocol/openid-connect/token"

    @property
    def keycloak_admin_base_url(self) -> str:
        return f"{self._kc_internal}/admin/realms/{self.KEYCLOAK_REALM}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
