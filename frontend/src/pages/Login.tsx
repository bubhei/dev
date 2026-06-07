import { CalendarCheck, Fingerprint, Loader2, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Navigate } from "react-router-dom";

import { startLoginFlow } from "@/lib/keycloak";
import { applyBrandingCssVars, useBranding } from "@/stores/branding";
import { useAuth } from "@/stores/auth";

export default function Login() {
  const accessToken = useAuth((s) => s.accessToken);
  const { branding } = useBranding();
  const [redirecting, setRedirecting] = useState(false);

  if (accessToken) return <Navigate to="/" replace />;

  async function handleLogin() {
    setRedirecting(true);
    applyBrandingCssVars(branding);
    await startLoginFlow(
      branding.keycloak_client_id,
      `${window.location.origin}/callback`,
      branding.subdomain,
    );
  }

  const HIGHLIGHTS = [
    { icon: CalendarCheck, text: "Real-time attendance from biometric devices" },
    { icon: ShieldCheck, text: "Tenant-isolated, RLS-secured data" },
    { icon: Fingerprint, text: "Encrypted biometric templates" },
  ];

  return (
    <div className="grid min-h-full lg:grid-cols-2">
      {/* Brand panel — fully driven by client branding */}
      <div
        className="relative hidden overflow-hidden lg:flex lg:flex-col lg:justify-between lg:p-12"
        style={{
          background: `linear-gradient(135deg, ${branding.primary_color} 0%, ${branding.secondary_color} 100%)`,
        }}
      >
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.06]"
          style={{
            backgroundImage:
              "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)",
            backgroundSize: "44px 44px",
          }}
        />

        <div className="relative flex items-center gap-3 text-white">
          {branding.logo_url ? (
            <img
              src={branding.logo_url}
              alt={branding.name}
              className="h-10 max-w-[160px] object-contain"
            />
          ) : (
            <>
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/15 backdrop-blur">
                <Fingerprint className="h-6 w-6" strokeWidth={2.25} />
              </div>
              <span className="text-xl font-bold tracking-tight">{branding.name}</span>
            </>
          )}
        </div>

        <div className="relative text-white">
          <h2 className="max-w-md text-3xl font-bold leading-tight tracking-tight">
            {branding.tagline ?? "Attendance, automated — from the gate to the guardian."}
          </h2>
          <ul className="mt-8 space-y-4">
            {HIGHLIGHTS.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-sm text-white/90">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/15 backdrop-blur">
                  <Icon className="h-4 w-4" />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>

        <div className="relative text-xs text-white/60">
          © {new Date().getFullYear()} {branding.name} · Secure school attendance
        </div>
      </div>

      {/* Sign-in panel */}
      <div className="flex items-center justify-center bg-slate-50 px-4 py-12">
        <div className="w-full max-w-sm animate-fade-in-up">
          {/* Mobile logo */}
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            {branding.logo_url ? (
              <img
                src={branding.logo_url}
                alt={branding.name}
                className="h-10 max-w-[140px] object-contain"
              />
            ) : (
              <>
                <div
                  className="flex h-10 w-10 items-center justify-center rounded-xl text-white shadow-glow"
                  style={{
                    background: `linear-gradient(135deg, ${branding.primary_color}, ${branding.secondary_color})`,
                  }}
                >
                  <Fingerprint className="h-6 w-6" strokeWidth={2.25} />
                </div>
                <span className="text-xl font-bold tracking-tight text-slate-900">
                  {branding.name}
                </span>
              </>
            )}
          </div>

          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Welcome back</h1>
          <p className="mt-1 text-sm text-slate-500">
            Sign in to your {branding.name} account
          </p>

          <div className="mt-8">
            <button
              onClick={handleLogin}
              disabled={redirecting}
              className="flex w-full items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold text-white shadow-sm transition-opacity hover:opacity-90 disabled:opacity-60"
              style={{ background: branding.primary_color }}
            >
              {redirecting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Redirecting to sign-in…
                </>
              ) : (
                <>
                  <ShieldCheck className="h-4 w-4" />
                  Continue with {branding.name} SSO
                </>
              )}
            </button>
          </div>

          {branding.support_email && (
            <p className="mt-6 text-center text-xs text-slate-400">
              Need help?{" "}
              <a
                href={`mailto:${branding.support_email}`}
                className="font-medium hover:underline"
                style={{ color: branding.primary_color }}
              >
                {branding.support_email}
              </a>
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
