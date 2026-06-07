/**
 * Keycloak PKCE authorization code flow helpers.
 *
 * The frontend redirects to KC for login, KC redirects back to /callback
 * with an authorization code, and this module exchanges the code for tokens.
 */

const KC_URL = import.meta.env.VITE_KEYCLOAK_URL ?? "http://localhost:8080";
const KC_REALM = import.meta.env.VITE_KEYCLOAK_REALM ?? "bioattend";

export function kcAuthEndpoint(): string {
  return `${KC_URL}/realms/${KC_REALM}/protocol/openid-connect/auth`;
}

export function kcTokenEndpoint(): string {
  return `${KC_URL}/realms/${KC_REALM}/protocol/openid-connect/token`;
}

export function kcLogoutEndpoint(): string {
  return `${KC_URL}/realms/${KC_REALM}/protocol/openid-connect/logout`;
}

// ----------------------------------------------------------------- PKCE

function randomBase64Url(length: number): string {
  const buf = crypto.getRandomValues(new Uint8Array(length));
  return btoa(String.fromCharCode(...buf))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

async function sha256Base64Url(plain: string): Promise<string> {
  const enc = new TextEncoder().encode(plain);
  const hash = await crypto.subtle.digest("SHA-256", enc);
  return btoa(String.fromCharCode(...new Uint8Array(hash)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

export async function startLoginFlow(
  clientId: string,
  redirectUri: string,
  subdomain: string,
): Promise<void> {
  const verifier = randomBase64Url(64);
  const challenge = await sha256Base64Url(verifier);
  const state = randomBase64Url(16);

  sessionStorage.setItem("pkce_verifier", verifier);
  sessionStorage.setItem("pkce_state", state);
  // Preserve subdomain so the callback page can restore tenant context.
  sessionStorage.setItem("pkce_subdomain", subdomain);

  const params = new URLSearchParams({
    client_id: clientId,
    redirect_uri: redirectUri,
    response_type: "code",
    scope: "openid email profile",
    code_challenge: challenge,
    code_challenge_method: "S256",
    state,
  });

  window.location.href = `${kcAuthEndpoint()}?${params.toString()}`;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  id_token: string;
  expires_in: number;
  session_state?: string;
}

export async function exchangeCode(
  code: string,
  clientId: string,
  redirectUri: string,
): Promise<TokenResponse> {
  const verifier = sessionStorage.getItem("pkce_verifier");
  if (!verifier) throw new Error("PKCE verifier missing from session storage");

  const body = new URLSearchParams({
    grant_type: "authorization_code",
    client_id: clientId,
    redirect_uri: redirectUri,
    code,
    code_verifier: verifier,
  });

  const resp = await fetch(kcTokenEndpoint(), {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: body.toString(),
  });

  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw new Error(err.error_description ?? "Token exchange failed");
  }

  sessionStorage.removeItem("pkce_verifier");
  sessionStorage.removeItem("pkce_state");

  return resp.json() as Promise<TokenResponse>;
}

export async function refreshToken(
  refreshToken: string,
  clientId: string,
): Promise<TokenResponse> {
  const body = new URLSearchParams({
    grant_type: "refresh_token",
    client_id: clientId,
    refresh_token: refreshToken,
  });

  const resp = await fetch(kcTokenEndpoint(), {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: body.toString(),
  });

  if (!resp.ok) throw new Error("Token refresh failed");
  return resp.json() as Promise<TokenResponse>;
}

export function buildLogoutUrl(clientId: string, idToken: string, redirectUri: string): string {
  const params = new URLSearchParams({
    client_id: clientId,
    id_token_hint: idToken,
    post_logout_redirect_uri: redirectUri,
  });
  return `${kcLogoutEndpoint()}?${params.toString()}`;
}
