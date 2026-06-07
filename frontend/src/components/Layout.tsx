import { useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  Building2,
  CalendarCheck,
  CreditCard,
  FileBarChart,
  Fingerprint,
  KeyRound,
  LayoutDashboard,
  LogOut,
  MonitorSmartphone,
  ScrollText,
  ShieldCheck,
  Users,
  UsersRound,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { api } from "@/lib/api";
import { buildLogoutUrl } from "@/lib/keycloak";
import { useBranding } from "@/stores/branding";
import { useAuth } from "@/stores/auth";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
  requiresPermission?: string;
}

const PLATFORM_NAV: NavItem[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/schools", label: "Clients", icon: Building2 },
  { to: "/onboarding/new", label: "Onboard client", icon: Building2 },
  { to: "/school-levels", label: "School levels", icon: Building2 },
  { to: "/active-users", label: "Active users", icon: Activity },
  { to: "/audit-log", label: "Audit log", icon: ScrollText },
];

const SCHOOL_NAV: NavItem[] = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/students", label: "Students", icon: Users },
  { to: "/guardians", label: "Guardians", icon: UsersRound },
  { to: "/devices", label: "Devices", icon: MonitorSmartphone },
  { to: "/attendance", label: "Attendance", icon: CalendarCheck },
  { to: "/notifications", label: "Notifications", icon: Bell },
  { to: "/users", label: "Users", icon: Users, requiresPermission: "users:read" },
  { to: "/roles", label: "Roles", icon: ShieldCheck, requiresPermission: "roles:read" },
  { to: "/access-control", label: "Access control", icon: KeyRound, requiresPermission: "roles:read" },
  { to: "/reports", label: "Reports", icon: FileBarChart },
  { to: "/billing", label: "Billing", icon: CreditCard },
];

function initials(value: string): string {
  const parts = value.trim().split(/[\s@.]+/).filter(Boolean);
  return (parts[0]?.[0] ?? "?").concat(parts[1]?.[0] ?? "").toUpperCase();
}

export default function Layout() {
  const user = useAuth((s) => s.user);
  const { idToken, subdomain } = useAuth();
  const { branding } = useBranding();
  const qc = useQueryClient();

  const [showSignOut, setShowSignOut] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  const isSuperAdmin = user?.role === "super_admin";
  const baseNav = isSuperAdmin ? PLATFORM_NAV : SCHOOL_NAV;
  const navItems = baseNav.filter((item) => {
    if (!item.requiresPermission) return true;
    return (
      user?.role === "school_admin" ||
      (user?.permissions?.includes(item.requiresPermission) ?? false)
    );
  });

  async function handleLogout() {
    setSigningOut(true);
    try {
      await api.post("/auth/logout", {}).catch(() => {});
      qc.clear();
      useAuth.getState().logout();
      // Redirect to KC logout which then sends user back to /login
      const logoutUrl = buildLogoutUrl(
        branding.keycloak_client_id,
        idToken ?? "",
        `${window.location.origin}/login`,
      );
      window.location.href = logoutUrl;
    } finally {
      setSigningOut(false);
    }
  }

  const displayName = user?.full_name || user?.email || "User";

  return (
    <div className="flex h-full bg-slate-50">
      {/* Sidebar */}
      <aside className="flex w-64 flex-col border-r border-slate-200/80 bg-white">
        {/* Logo / brand header */}
        <div className="flex items-center gap-3 px-6 py-5">
          {branding.logo_url ? (
            <img
              src={branding.logo_url}
              alt={branding.name}
              className="h-9 max-w-[120px] object-contain"
            />
          ) : (
            <>
              <div
                className="flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-glow"
                style={{
                  background: `linear-gradient(135deg, ${branding.primary_color}, ${branding.secondary_color})`,
                }}
              >
                <Fingerprint className="h-5 w-5" strokeWidth={2.25} />
              </div>
              <div className="leading-tight">
                <div className="text-base font-bold tracking-tight text-slate-900">
                  {branding.name}
                </div>
                <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  Attendance
                </div>
              </div>
            </>
          )}
        </div>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-2">
          <div className="px-3 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            Menu
          </div>
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? "bg-[color-mix(in_srgb,var(--brand-primary)_8%,white)] text-[var(--brand-primary)]"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <span
                        className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full"
                        style={{ background: branding.primary_color }}
                      />
                    )}
                    <Icon
                      className={`h-[18px] w-[18px] transition-colors ${
                        isActive
                          ? "text-[var(--brand-primary)]"
                          : "text-slate-400 group-hover:text-slate-600"
                      }`}
                      strokeWidth={2}
                    />
                    {item.label}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* Sidebar footer */}
        <div className="border-t border-slate-200/80 p-3">
          <div className="mb-2 flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-2 text-xs text-slate-500">
            <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-500" />
            <span className="truncate">
              {subdomain ? (
                <>
                  <span className="font-semibold text-slate-700">{branding.name}</span>
                </>
              ) : (
                "Platform admin"
              )}
            </span>
          </div>
          <button
            onClick={() => setShowSignOut(true)}
            className="btn-ghost w-full justify-start text-slate-600"
          >
            <LogOut className="h-[18px] w-[18px]" />
            Sign out
          </button>
        </div>
      </aside>

      {/* Main column */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/80 px-6 backdrop-blur">
          <span className="badge bg-slate-100 capitalize text-slate-700 ring-slate-200">
            {user?.role?.replace("_", " ") ?? "—"}
          </span>

          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <div className="text-sm font-semibold leading-tight text-slate-800">
                {displayName}
              </div>
              <div className="text-xs text-slate-400">{user?.email}</div>
            </div>
            <div
              className="flex h-9 w-9 items-center justify-center rounded-full text-xs font-bold text-white shadow-soft"
              style={{
                background: `linear-gradient(135deg, ${branding.primary_color}, ${branding.secondary_color})`,
              }}
            >
              {initials(displayName)}
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-auto p-6 lg:p-8">
          <div className="mx-auto max-w-7xl animate-fade-in">
            <Outlet />
          </div>
        </main>
      </div>

      {/* Sign-out modal */}
      {showSignOut && (
        <div
          className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm"
          onClick={() => !signingOut && setShowSignOut(false)}
        >
          <div
            className="card w-full max-w-sm animate-fade-in-up p-6 text-center"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-red-50 text-red-600">
              <LogOut className="h-6 w-6" />
            </div>
            <h3 className="mt-4 text-lg font-semibold text-slate-900">Sign out?</h3>
            <p className="mt-1 text-sm text-slate-500">
              You're signed in as{" "}
              <span className="font-medium text-slate-700">{displayName}</span>. You'll need to
              sign in again to continue.
            </p>
            <div className="mt-6 flex gap-3">
              <button
                className="btn-ghost flex-1"
                onClick={() => setShowSignOut(false)}
                disabled={signingOut}
              >
                Cancel
              </button>
              <button
                className="btn-danger flex-1"
                onClick={handleLogout}
                disabled={signingOut}
              >
                {signingOut ? "Signing out…" : "Sign out"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
