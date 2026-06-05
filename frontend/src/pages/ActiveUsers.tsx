import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Ban,
  Building2,
  Search,
  ShieldAlert,
  UserCheck,
  UserRound,
  Users,
  Wifi,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import ConfirmDialog from "@/components/ConfirmDialog";
import { errorMessage } from "@/lib/api";
import { activeUsersSummary, listActiveUsers, listSchools, setUserAccess } from "@/lib/endpoints";
import { useAuth } from "@/stores/auth";
import type { ActiveUser } from "@/types";

const ROLES = [
  { slug: "super_admin", label: "Super Admin" },
  { slug: "school_admin", label: "School Admin" },
  { slug: "principal", label: "Principal" },
  { slug: "teacher", label: "Teacher" },
  { slug: "attendance_officer", label: "Attendance Officer" },
  { slug: "viewer", label: "Viewer" },
];
const ROLE_LABELS: Record<string, string> = Object.fromEntries(ROLES.map((r) => [r.slug, r.label]));

function relativeTime(iso: string | null): string {
  if (!iso) return "never";
  const secs = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (secs < 60) return "just now";
  if (secs < 3600) return `${Math.floor(secs / 60)}m ago`;
  if (secs < 86400) return `${Math.floor(secs / 3600)}h ago`;
  return `${Math.floor(secs / 86400)}d ago`;
}

function StatCard({
  label,
  value,
  icon: Icon,
  accent,
}: {
  label: string;
  value: number | string;
  icon: typeof Users;
  accent: string;
}) {
  return (
    <div className="card p-5">
      <div className="flex items-start justify-between">
        <div className="text-sm font-medium text-slate-500">{label}</div>
        <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${accent}`}>
          <Icon className="h-5 w-5" />
        </span>
      </div>
      <div className="mt-2 text-3xl font-bold tracking-tight text-slate-900">{value}</div>
    </div>
  );
}

function StatusBadge({ u }: { u: ActiveUser }) {
  if (u.online)
    return (
      <span className="badge bg-emerald-50 text-emerald-700 ring-emerald-100">
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />
        Online
      </span>
    );
  if (u.signed_in)
    return (
      <span className="badge bg-blue-50 text-blue-700 ring-blue-100">
        <span className="h-1.5 w-1.5 rounded-full bg-blue-500" />
        Signed in
      </span>
    );
  return (
    <span className="badge bg-slate-100 text-slate-500 ring-slate-200">
      <span className="h-1.5 w-1.5 rounded-full bg-slate-400" />
      Offline
    </span>
  );
}

export default function ActiveUsers() {
  const qc = useQueryClient();
  const user = useAuth((s) => s.user);
  const isSuperAdmin = user?.role === "super_admin";

  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [role, setRole] = useState("");
  const [schoolId, setSchoolId] = useState("");
  const [status, setStatus] = useState<"" | "online" | "signed_in" | "offline" | "inactive">("");
  const [confirmRevoke, setConfirmRevoke] = useState<{ id: string; name: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(query.trim()), 300);
    return () => clearTimeout(t);
  }, [query]);

  const schools = useQuery({ queryKey: ["schools"], queryFn: listSchools, enabled: isSuperAdmin });

  const summary = useQuery({
    queryKey: ["active-users-summary"],
    queryFn: activeUsersSummary,
    enabled: isSuperAdmin,
    refetchInterval: 30_000,
  });

  const params = useMemo(
    () => ({
      q: debounced.length >= 2 ? debounced : undefined,
      role: role || undefined,
      school_id: schoolId || undefined,
      signed_in: status === "signed_in" ? true : status === "offline" ? false : undefined,
      online_only: status === "online" || undefined,
      is_active: status === "inactive" ? false : true,
    }),
    [debounced, role, schoolId, status],
  );

  const list = useQuery({
    queryKey: ["active-users", params],
    queryFn: () => listActiveUsers(params),
    enabled: isSuperAdmin,
    refetchInterval: 30_000,
  });

  const access = useMutation({
    mutationFn: (vars: { id: string; active: boolean }) => setUserAccess(vars.id, vars.active),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["active-users"] });
      qc.invalidateQueries({ queryKey: ["active-users-summary"] });
      setConfirmRevoke(null);
      setError(null);
    },
    onError: (e) => {
      setError(errorMessage(e, "Could not update access"));
      setConfirmRevoke(null);
    },
  });

  if (!isSuperAdmin) {
    return (
      <div className="card flex items-center gap-3 p-6 text-sm text-slate-600">
        <ShieldAlert className="h-5 w-5 text-amber-500" />
        The active-users directory is available to platform super admins only.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="page-title">Active users</h1>
        <p className="page-subtitle">
          Everyone using BioAttend across all schools — live (refreshes automatically).
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          label="Active accounts"
          value={summary.data?.total_active ?? "—"}
          icon={Users}
          accent="bg-brand-50 text-brand-600 ring-1 ring-inset ring-brand-100"
        />
        <StatCard
          label="Signed in"
          value={summary.data?.signed_in ?? "—"}
          icon={UserRound}
          accent="bg-blue-50 text-blue-600 ring-1 ring-inset ring-blue-100"
        />
        <StatCard
          label="Online now"
          value={summary.data?.online ?? "—"}
          icon={Wifi}
          accent="bg-emerald-50 text-emerald-600 ring-1 ring-inset ring-emerald-100"
        />
      </div>

      {/* Filters */}
      <div className="card flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[14rem] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input pl-10"
            placeholder="Search by name or email…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <select
          className="input w-auto"
          value={schoolId}
          onChange={(e) => setSchoolId(e.target.value)}
        >
          <option value="">All schools</option>
          {schools.data?.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
        <select className="input w-auto" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="">All roles</option>
          {ROLES.map((r) => (
            <option key={r.slug} value={r.slug}>
              {r.label}
            </option>
          ))}
        </select>
        <select
          className="input w-auto"
          value={status}
          onChange={(e) => setStatus(e.target.value as typeof status)}
        >
          <option value="">Any status</option>
          <option value="online">Online now</option>
          <option value="signed_in">Signed in</option>
          <option value="offline">Offline</option>
          <option value="inactive">Revoked (inactive)</option>
        </select>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100">
          {error}
        </div>
      )}

      <div className="card overflow-hidden">
        <table className="table">
          <thead>
            <tr>
              <th>User</th>
              <th>Role</th>
              <th>School</th>
              <th>Status</th>
              <th>Last seen</th>
              <th className="w-32" />
            </tr>
          </thead>
          <tbody>
            {list.isLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  Loading…
                </td>
              </tr>
            )}
            {list.data?.map((u) => (
              <tr key={u.id}>
                <td>
                  <div className="font-medium text-slate-800">{u.full_name || "—"}</div>
                  <div className="font-mono text-xs text-slate-500">{u.email}</div>
                </td>
                <td>
                  <span className="badge bg-slate-100 capitalize text-slate-600 ring-slate-200">
                    {ROLE_LABELS[u.role] ?? u.role.replace("_", " ")}
                  </span>
                </td>
                <td>
                  {u.school ? (
                    <span className="inline-flex items-center gap-1.5 text-sm text-slate-700">
                      <Building2 className="h-3.5 w-3.5 text-slate-400" />
                      {u.school.name}
                    </span>
                  ) : (
                    <span className="badge bg-violet-50 text-violet-700 ring-violet-100">
                      Platform
                    </span>
                  )}
                </td>
                <td>
                  {u.is_active ? (
                    <StatusBadge u={u} />
                  ) : (
                    <span className="badge bg-red-50 text-red-600 ring-red-100">revoked</span>
                  )}
                </td>
                <td className="text-slate-500">{relativeTime(u.last_seen_at)}</td>
                <td className="text-right">
                  {u.id === user?.id ? (
                    <span className="text-xs text-slate-400">you</span>
                  ) : u.is_active ? (
                    <button
                      className="btn-ghost px-2.5 py-1.5 text-xs text-red-600 hover:bg-red-50"
                      onClick={() => setConfirmRevoke({ id: u.id, name: u.full_name || u.email })}
                      title="Revoke this user's access"
                    >
                      <Ban className="h-3.5 w-3.5" />
                      Revoke
                    </button>
                  ) : (
                    <button
                      className="btn-ghost px-2.5 py-1.5 text-xs text-emerald-700 hover:bg-emerald-50"
                      onClick={() => access.mutate({ id: u.id, active: true })}
                      disabled={access.isPending}
                      title="Restore this user's access"
                    >
                      <UserCheck className="h-3.5 w-3.5" />
                      Restore
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {list.data && list.data.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                  <Activity className="mx-auto mb-2 h-8 w-8 text-slate-300" />
                  No users match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <ConfirmDialog
        open={!!confirmRevoke}
        danger
        title="Revoke access?"
        message={
          <>
            <span className="font-medium">{confirmRevoke?.name}</span> will be signed out
            immediately and blocked from signing in until restored.
          </>
        }
        confirmLabel="Revoke access"
        pending={access.isPending}
        onConfirm={() => confirmRevoke && access.mutate({ id: confirmRevoke.id, active: false })}
        onCancel={() => setConfirmRevoke(null)}
      />
    </div>
  );
}
