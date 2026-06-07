/**
 * Keycloak PKCE callback handler.
 *
 * KC redirects here after successful login with ?code=...&state=...
 * We exchange the code for tokens, fetch the DB user profile, then
 * redirect to the dashboard.
 */

import { AlertCircle, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { api } from "@/lib/api";
import { exchangeCode } from "@/lib/keycloak";
import { applyBrandingCssVars, applyBrandingMeta, useBranding } from "@/stores/branding";
import { useAuth } from "@/stores/auth";
import type { User } from "@/types";

export default function AuthCallback() {
  const navigate = useNavigate();
  const { branding } = useBranding();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    const state = params.get("state");
    const storedState = sessionStorage.getItem("pkce_state");
    const subdomain = sessionStorage.getItem("pkce_subdomain") ?? "";

    if (!code) {
      const errParam = params.get("error");
      setError(
        errParam
          ? (params.get("error_description") ?? "Keycloak returned an error.")
          : "No authorization code received from Keycloak.",
      );
      return;
    }

    // storedState is null when StrictMode runs this effect a second time after
    // the first run already consumed it — just exit silently, the first exchange
    // is already in flight.
    if (!storedState) return;
    if (state !== storedState) {
      setError("OAuth state mismatch — possible CSRF. Please try logging in again.");
      return;
    }

    // Consume state before the async work so the StrictMode second run exits above.
    sessionStorage.removeItem("pkce_state");

    const redirectUri = `${window.location.origin}/callback`;

    async function finish() {
      try {
        const tokens = await exchangeCode(code!, branding.keycloak_client_id, redirectUri);

        useAuth.getState().setTokens(tokens.access_token, tokens.refresh_token, tokens.id_token);
        useAuth.getState().setSubdomain(subdomain);

        // Re-fetch school branding now that the subdomain is known, so the
        // sidebar immediately shows the school name/logo instead of "BioAttend".
        if (subdomain) {
          try {
            const apiBase = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";
            const resp = await fetch(`${apiBase}/branding`, {
              headers: { "X-Tenant-Subdomain": subdomain },
            });
            if (resp.ok) {
              const b = await resp.json();
              useBranding.getState().setBranding(b);
              applyBrandingCssVars(b);
              applyBrandingMeta(b);
            }
          } catch { /* keep existing branding */ }
        }

        const { data: user } = await api.get<User>("/auth/me");
        useAuth.getState().setUser(user);

        sessionStorage.removeItem("pkce_subdomain");
        navigate(user.role === "super_admin" ? "/schools" : "/dashboard", { replace: true });
      } catch (err) {
        setError(err instanceof Error ? err.message : "Authentication failed. Please try again.");
      }
    }

    finish();
    // No cleanup: we intentionally let the exchange complete even if StrictMode
    // mounts this component a second time. The storedState guard above ensures
    // the second run exits before doing any work.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (error) {
    return (
      <div className="flex min-h-full items-center justify-center bg-slate-50 p-6">
        <div className="card w-full max-w-sm p-6 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-red-50 text-red-600">
            <AlertCircle className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-lg font-semibold text-slate-900">Login failed</h2>
          <p className="mt-2 text-sm text-slate-500">{error}</p>
          <button
            className="btn-primary mt-6 w-full"
            onClick={() => navigate("/login", { replace: true })}
          >
            Back to login
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-full items-center justify-center bg-slate-50">
      <div className="flex flex-col items-center gap-3 text-slate-500">
        <Loader2 className="h-8 w-8 animate-spin" style={{ color: branding.primary_color }} />
        <span className="text-sm">Completing sign-in…</span>
      </div>
    </div>
  );
}
