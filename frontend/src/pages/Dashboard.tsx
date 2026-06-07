import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Building2,
  MonitorSmartphone,
  Users,
  Wifi,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router-dom";

import { listDevices, listSchools, listStudents } from "@/lib/endpoints";
import { useAuth } from "@/stores/auth";

type Accent = "indigo" | "violet" | "emerald";

const ACCENTS: Record<Accent, { icon: string; ring: string }> = {
  indigo: { icon: "bg-brand-50 text-brand-600", ring: "ring-brand-100" },
  violet: { icon: "bg-violet-50 text-violet-600", ring: "ring-violet-100" },
  emerald: { icon: "bg-emerald-50 text-emerald-600", ring: "ring-emerald-100" },
};

function StatCard({
  label,
  value,
  icon: Icon,
  accent,
  loading,
  hint,
}: {
  label: string;
  value: string | number;
  icon: LucideIcon;
  accent: Accent;
  loading?: boolean;
  hint?: string;
}) {
  const a = ACCENTS[accent];
  return (
    <div className="card-hover p-5">
      <div className="flex items-start justify-between">
        <div className="text-sm font-medium text-slate-500">{label}</div>
        <span className={`flex h-10 w-10 items-center justify-center rounded-xl ring-1 ring-inset ${a.icon} ${a.ring}`}>
          <Icon className="h-5 w-5" />
        </span>
      </div>
      {loading ? (
        <div className="mt-3 h-9 w-20 skeleton" />
      ) : (
        <div className="mt-2 text-3xl font-bold tracking-tight text-slate-900">{value}</div>
      )}
      {hint && <div className="mt-1 text-xs text-slate-400">{hint}</div>}
    </div>
  );
}

function SuperAdminDashboard({ firstName }: { firstName: string }) {
  const schools = useQuery({ queryKey: ["schools"], queryFn: listSchools });

  const total = schools.data?.length ?? 0;
  const active = schools.data?.filter((s) => s.status === "active").length ?? 0;
  const onboarding = schools.data?.filter((s) => s.onboarding_step !== "active").length ?? 0;

  return (
    <div className="space-y-8">
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-brand-600 to-brand-800 p-6 text-white shadow-lift sm:p-8">
        <div
          className="pointer-events-none absolute inset-0 opacity-10"
          style={{
            backgroundImage:
              "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)",
            backgroundSize: "40px 40px",
          }}
        />
        <div className="relative">
          <p className="text-sm font-medium text-white/70">
            {new Date().toLocaleDateString(undefined, {
              weekday: "long",
              year: "numeric",
              month: "long",
              day: "numeric",
            })}
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">
            Welcome back, {firstName}
          </h1>
          <p className="mt-2 max-w-lg text-sm text-white/80">
            Platform overview — manage clients and monitor the system.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          label="Total clients"
          value={total || "—"}
          icon={Building2}
          accent="indigo"
          loading={schools.isLoading}
          hint="Schools / organisations"
        />
        <StatCard
          label="Active clients"
          value={active || "—"}
          icon={Building2}
          accent="emerald"
          loading={schools.isLoading}
          hint="Fully onboarded and live"
        />
        <StatCard
          label="In onboarding"
          value={onboarding || "—"}
          icon={Building2}
          accent="violet"
          loading={schools.isLoading}
          hint="Setup not yet complete"
        />
      </div>

      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Quick actions
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {[
            { to: "/schools", label: "View all clients", icon: Building2 },
            { to: "/onboarding/new", label: "Onboard new client", icon: Building2 },
          ].map(({ to, label, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              className="card-hover group flex items-center justify-between p-4"
            >
              <span className="flex items-center gap-3 text-sm font-medium text-slate-700">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-100 text-slate-500 transition-colors group-hover:bg-brand-50 group-hover:text-brand-600">
                  <Icon className="h-[18px] w-[18px]" />
                </span>
                {label}
              </span>
              <ArrowRight className="h-4 w-4 text-slate-300 transition-all group-hover:translate-x-0.5 group-hover:text-brand-500" />
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}

function SchoolDashboard({ firstName }: { firstName: string }) {
  const students = useQuery({
    queryKey: ["students", { limit: 1, offset: 0 }],
    queryFn: () => listStudents({ limit: 1, offset: 0 }),
  });
  const devices = useQuery({ queryKey: ["devices"], queryFn: listDevices });

  const totalDevices = devices.data?.length ?? 0;
  const onlineDevices = devices.data?.filter((d) => d.online).length ?? 0;

  return (
    <div className="space-y-8">
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-brand-600 to-brand-800 p-6 text-white shadow-lift sm:p-8">
        <div
          className="pointer-events-none absolute inset-0 opacity-10"
          style={{
            backgroundImage:
              "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)",
            backgroundSize: "40px 40px",
          }}
        />
        <div className="relative">
          <p className="text-sm font-medium text-white/70">
            {new Date().toLocaleDateString(undefined, {
              weekday: "long",
              year: "numeric",
              month: "long",
              day: "numeric",
            })}
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">
            Welcome back, {firstName}
          </h1>
          <p className="mt-2 max-w-lg text-sm text-white/80">
            Here's a snapshot of your school's attendance system today.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          label="Students"
          value={students.data?.total ?? "—"}
          icon={Users}
          accent="indigo"
          loading={students.isLoading}
          hint="Enrolled in this school"
        />
        <StatCard
          label="Devices"
          value={totalDevices || "—"}
          icon={MonitorSmartphone}
          accent="violet"
          loading={devices.isLoading}
          hint="Registered biometric units"
        />
        <StatCard
          label="Devices online"
          value={devices.isLoading ? "—" : onlineDevices}
          icon={Wifi}
          accent="emerald"
          loading={devices.isLoading}
          hint={totalDevices ? `${onlineDevices} of ${totalDevices} reporting` : "No devices yet"}
        />
      </div>

      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Quick actions
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          {[
            { to: "/students", label: "Manage students", icon: Users },
            { to: "/devices", label: "Manage devices", icon: MonitorSmartphone },
            { to: "/attendance", label: "View attendance", icon: Wifi },
          ].map(({ to, label, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              className="card-hover group flex items-center justify-between p-4"
            >
              <span className="flex items-center gap-3 text-sm font-medium text-slate-700">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-100 text-slate-500 transition-colors group-hover:bg-brand-50 group-hover:text-brand-600">
                  <Icon className="h-[18px] w-[18px]" />
                </span>
                {label}
              </span>
              <ArrowRight className="h-4 w-4 text-slate-300 transition-all group-hover:translate-x-0.5 group-hover:text-brand-500" />
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const user = useAuth((s) => s.user);
  const firstName = user?.full_name?.split(" ")[0] || user?.email || "there";

  if (user?.role === "super_admin") {
    return <SuperAdminDashboard firstName={firstName} />;
  }
  return <SchoolDashboard firstName={firstName} />;
}
