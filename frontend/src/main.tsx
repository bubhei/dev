import { QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import App from "@/App";
import { queryClient } from "@/lib/queryClient";
import { applyBrandingCssVars, applyBrandingMeta, useBranding } from "@/stores/branding";
import { useAuth } from "@/stores/auth";

import "@/index.css";

/** Derive the school subdomain from the browser hostname.
 *  e.g. greenfield.platform.com → "greenfield"
 *       localhost:5173           → "" (platform admin)
 */
function subdomainFromHost(): string {
  const host = window.location.hostname;
  if (host === "localhost" || /^\d+\.\d+\.\d+\.\d+$/.test(host)) return "";
  const parts = host.split(".");
  return parts.length >= 3 ? parts[0] : "";
}

async function bootstrap() {
  const subdomain = subdomainFromHost();

  // Persist subdomain derived from URL into the auth store so API requests
  // carry the correct X-Tenant-Subdomain header.
  if (subdomain && !useAuth.getState().subdomain) {
    useAuth.getState().setSubdomain(subdomain);
  }

  // Fetch branding from the public endpoint (no auth required).
  try {
    const apiBase = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";
    const headers: Record<string, string> = {};
    if (subdomain) headers["X-Tenant-Subdomain"] = subdomain;

    const resp = await fetch(`${apiBase}/branding`, { headers });
    if (resp.ok) {
      const branding = await resp.json();
      useBranding.getState().setBranding(branding);
      applyBrandingCssVars(branding);
      applyBrandingMeta(branding);
    }
  } catch {
    // Silently fall back to platform defaults already in the store.
  }

  ReactDOM.createRoot(document.getElementById("root")!).render(
    <React.StrictMode>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </QueryClientProvider>
    </React.StrictMode>,
  );
}

bootstrap();
