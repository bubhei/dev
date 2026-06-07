"""Public branding response — served without authentication.

The frontend fetches this at app boot to apply the school's white-label
colors, logo, and name to the UI.
"""

from pydantic import BaseModel


class BrandingOut(BaseModel):
    name: str
    subdomain: str
    logo_url: str | None
    favicon_url: str | None
    primary_color: str
    secondary_color: str
    tagline: str | None
    support_email: str | None
    # KC client_id the frontend should use for PKCE redirect
    keycloak_client_id: str
