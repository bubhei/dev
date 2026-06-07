import { create } from "zustand";

import type { Branding } from "@/types";

const PLATFORM_DEFAULTS: Branding = {
  name: "BioAttend",
  subdomain: "",
  logo_url: null,
  favicon_url: null,
  primary_color: "#4f46e5",
  secondary_color: "#818cf8",
  tagline: "Attendance, automated.",
  support_email: null,
  keycloak_client_id: "bioattend-platform",
};

interface BrandingState {
  branding: Branding;
  loaded: boolean;
  setBranding: (b: Branding) => void;
  reset: () => void;
}

export const useBranding = create<BrandingState>((set) => ({
  branding: PLATFORM_DEFAULTS,
  loaded: false,
  setBranding: (b) => set({ branding: b, loaded: true }),
  reset: () => set({ branding: PLATFORM_DEFAULTS, loaded: false }),
}));

/** Apply CSS custom properties for the current branding to :root. */
export function applyBrandingCssVars(b: Branding): void {
  const root = document.documentElement;
  root.style.setProperty("--brand-primary", b.primary_color);
  root.style.setProperty("--brand-secondary", b.secondary_color);
}

/** Update the browser tab title and favicon. */
export function applyBrandingMeta(b: Branding): void {
  document.title = b.name;
  if (b.favicon_url) {
    let link = document.querySelector<HTMLLinkElement>("link[rel~='icon']");
    if (!link) {
      link = document.createElement("link");
      link.rel = "icon";
      document.head.appendChild(link);
    }
    link.href = b.favicon_url;
  }
}
