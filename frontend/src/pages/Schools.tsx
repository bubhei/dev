import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Building2,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Globe,
  KeyRound,
  Plus,
  Search,
  ShieldAlert,
  UserCheck,
  UserRound,
  UserX,
  X,
} from "lucide-react";
import { Fragment, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { errorMessage } from "@/lib/api";
import {
  createSchool,
  listSchools,
  listSchoolUsers,
  resetUserPassword,
  searchSchoolUsers,
  updateSchoolUser,
} from "@/lib/endpoints";
import { useAuth } from "@/stores/auth";
import type { School, SchoolStatus } from "@/types";

const STATUS_STYLES: Record<SchoolStatus, string> = {
  active: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  inactive: "bg-slate-100 text-slate-600 ring-slate-200",
  suspended: "bg-red-50 text-red-700 ring-red-100",
};

const SEARCH_ROLES = [
  { slug: "super_admin", label: "Super Admin" },
  { slug: "school_admin", label: "School Admin" },
  { slug: "principal", label: "Principal" },
  { slug: "teacher", label: "Teacher" },
  { slug: "attendance_officer", label: "Attendance Officer" },
  { slug: "viewer", label: "Viewer" },
];

const ROLE_LABELS: Record<string, string> = Object.fromEntries(
  SEARCH_ROLES.map((r) => [r.slug, r.label]),
);

export default function Schools() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const user = useAuth((s) => s.user);
  const isSuperAdmin = user?.role === "super_admin";

  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [subdomain, setSubdomain] = useState("");
  const [timezone, setTimezone] = useState("Africa/Nairobi");
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  function toggleExpand(schoolId: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      next.has(schoolId) ? next.delete(schoolId) : next.add(schoolId);
      return next;
    });
  }

  const schools = useQuery({
    queryKey: ["schools"],
    queryFn: listSchools,
    enabled: isSuperAdmin,
  });

  // Platform-wide user search (debounced text + role/status filters).
  const [userQuery, setUserQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [activeFilter, setActiveFilter] = useState<"" | "active" | "inactive">("");
  useEffect(() => {
    const t = setTimeout(() => setDebounced(userQuery.trim()), 300);
    return () => clearTimeout(t);
  }, [userQuery]);

  const isActiveParam =
    activeFilter === "active" ? true : activeFilter === "inactive" ? false : undefined;
  const searchActive = debounced.length >= 2 || roleFilter !== "" || activeFilter !== "";
  const userSearch = useQuery({
    queryKey: ["user-search", debounced, roleFilter, activeFilter],
    queryFn: () =>
      searchSchoolUsers({
        q: debounced.length >= 2 ? debounced : undefined,
        role: roleFilter || undefined,
        is_active: isActiveParam,
      }),
    enabled: isSuperAdmin && searchActive,
  });

  const create = useMutation({
    mutationFn: () => createSchool({ name, subdomain, timezone }),
    onSuccess: (school) => {
      qc.invalidateQueries({ queryKey: ["schools"] });
      // Jump straight into the new school to add its first admin.
      navigate(`/schools/${school.id}`);
    },
    onError: (e) => setError(errorMessage(e, "Could not create school")),
  });

  if (!isSuperAdmin) {
    return (
      <div className="card flex items-center gap-3 p-6 text-sm text-slate-600">
        <ShieldAlert className="h-5 w-5 text-amber-500" />
        Schools are managed by platform super admins only.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="page-title">Schools</h1>
          <p className="page-subtitle">Create and manage tenant schools on the platform.</p>
        </div>
        <button className="btn-primary" onClick={() => setShowForm((v) => !v)}>
          {showForm ? <X className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
          {showForm ? "Cancel" : "Add school"}
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            create.mutate();
          }}
          className="card animate-fade-in grid grid-cols-1 gap-4 p-5 sm:grid-cols-3"
        >
          <div>
            <label className="label">School name</label>
            <input
              className="input"
              placeholder="Greenfield Academy"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="label">Subdomain</label>
            <input
              className="input"
              placeholder="greenfield"
              value={subdomain}
              onChange={(e) => setSubdomain(e.target.value.toLowerCase())}
              required
            />
            <p className="mt-1 text-xs text-slate-400">Lowercase letters, numbers, hyphens.</p>
          </div>
          <div>
            <label className="label">Timezone</label>
            <input
              className="input"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
            />
          </div>
          {error && (
            <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100 sm:col-span-3">
              {error}
            </div>
          )}
          <div className="sm:col-span-3">
            <button className="btn-primary" disabled={create.isPending}>
              {create.isPending ? "Creating…" : "Create school"}
            </button>
          </div>
        </form>
      )}

      {/* Find a user across all schools */}
      <div className="card p-5">
        <label className="label flex items-center gap-2">
          <Search className="h-4 w-4 text-brand-600" />
          Find a user across schools
        </label>
        <div className="flex flex-wrap gap-3">
          <div className="relative min-w-[16rem] flex-1">
            <UserRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              className="input pl-10"
              placeholder="Search by email or name…"
              value={userQuery}
              onChange={(e) => setUserQuery(e.target.value)}
            />
          </div>
          <select
            className="input w-auto"
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            aria-label="Filter by role"
          >
            <option value="">All roles</option>
            {SEARCH_ROLES.map((r) => (
              <option key={r.slug} value={r.slug}>
                {r.label}
              </option>
            ))}
          </select>
          <select
            className="input w-auto"
            value={activeFilter}
            onChange={(e) => setActiveFilter(e.target.value as "" | "active" | "inactive")}
            aria-label="Filter by status"
          >
            <option value="">Any status</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
          </select>
        </div>
        {!searchActive && (
          <p className="mt-2 text-xs text-slate-400">
            Type at least 2 characters or pick a filter to search.
          </p>
        )}

        {searchActive && (
          <div className="mt-3 divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200">
            {userSearch.isLoading && (
              <div className="px-4 py-3 text-sm text-slate-400">Searching…</div>
            )}
            {userSearch.data?.length === 0 && (
              <div className="px-4 py-3 text-sm text-slate-400">No users found.</div>
            )}
            {userSearch.data?.map((u) => (
              <button
                key={u.id}
                onClick={() => u.school && navigate(`/schools/${u.school.id}?highlight=${u.id}`)}
                disabled={!u.school}
                className="group flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors enabled:hover:bg-brand-50/50 disabled:cursor-default"
              >
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium text-slate-800">
                    {u.full_name || u.email}
                  </div>
                  <div className="truncate font-mono text-xs text-slate-500">{u.email}</div>
                </div>
                <div className="flex shrink-0 items-center gap-3">
                  {!u.is_active && (
                    <span className="badge bg-red-50 text-red-600 ring-red-100">inactive</span>
                  )}
                  <span className="badge bg-slate-100 capitalize text-slate-600 ring-slate-200">
                    {u.role.replace("_", " ")}
                  </span>
                  {u.school ? (
                    <span className="inline-flex items-center gap-1.5 text-sm">
                      <Building2 className="h-4 w-4 text-slate-400" />
                      <span className="font-medium text-slate-700">{u.school.name}</span>
                      <span className="font-mono text-xs text-slate-400">
                        {u.school.subdomain}
                      </span>
                      <ChevronRight className="h-4 w-4 text-slate-300 group-hover:text-brand-500" />
                    </span>
                  ) : (
                    <span className="badge bg-violet-50 text-violet-700 ring-violet-100">
                      Platform
                    </span>
                  )}
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="card overflow-hidden">
        <table className="table">
          <thead>
            <tr>
              <th>School</th>
              <th>Subdomain</th>
              <th>Status</th>
              <th>Timezone</th>
              <th className="w-10" />
            </tr>
          </thead>
          <tbody>
            {schools.isLoading && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                  Loading…
                </td>
              </tr>
            )}
            {schools.data?.map((s) => {
              const isOpen = expanded.has(s.id);
              return (
                <Fragment key={s.id}>
                  <tr
                    onClick={() => toggleExpand(s.id)}
                    className={`group cursor-pointer ${isOpen ? "bg-brand-50/40" : ""}`}
                  >
                    <td className="font-medium text-slate-800">
                      <span className="flex items-center gap-2">
                        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-500">
                          <Building2 className="h-4 w-4" />
                        </span>
                        {s.name}
                      </span>
                    </td>
                    <td>
                      <span className="inline-flex items-center gap-1 font-mono text-xs text-slate-600">
                        <Globe className="h-3 w-3 text-slate-400" />
                        {s.subdomain}
                      </span>
                    </td>
                    <td>
                      <span className={`badge ${STATUS_STYLES[s.status]}`}>{s.status}</span>
                    </td>
                    <td className="text-slate-500">{s.timezone}</td>
                    <td className="text-right">
                      <ChevronDown
                        className={`ml-auto h-4 w-4 text-slate-400 transition-transform group-hover:text-brand-500 ${
                          isOpen ? "rotate-180" : ""
                        }`}
                      />
                    </td>
                  </tr>
                  {isOpen && (
                    <tr className="bg-slate-50/60">
                      <td colSpan={5} className="px-4 py-4">
                        <SchoolUsersPanel school={s} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
            {schools.data && schools.data.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                  No schools yet — create your first tenant above.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** Inline, lazily-loaded list of a school's users (rendered when a row expands). */
function SchoolUsersPanel({ school }: { school: School }) {
  const qc = useQueryClient();
  const [resetResult, setResetResult] = useState<{ email: string; password: string } | null>(null);
  const [copied, setCopied] = useState(false);

  const users = useQuery({
    queryKey: ["school-users", school.subdomain],
    queryFn: () => listSchoolUsers(school.subdomain),
  });

  const resetMut = useMutation({
    mutationFn: (userId: string) => resetUserPassword(school.subdomain, userId),
    onSuccess: (r) => {
      setResetResult({ email: r.email, password: r.temporary_password });
      setCopied(false);
    },
  });

  const activeMut = useMutation({
    mutationFn: (vars: { userId: string; is_active: boolean }) =>
      updateSchoolUser(school.subdomain, vars.userId, { is_active: vars.is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["school-users", school.subdomain] }),
  });

  async function copyTemp() {
    if (!resetResult) return;
    try {
      await navigator.clipboard.writeText(resetResult.password);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable */
    }
  }

  return (
    <div className="animate-fade-in rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Users {users.data ? `(${users.data.length})` : ""}
        </span>
        <Link
          to={`/schools/${school.id}`}
          className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline"
        >
          Manage school
          <ChevronRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      {resetResult && (
        <div className="border-b border-amber-100 bg-amber-50 px-4 py-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-amber-800">
            <KeyRound className="h-3.5 w-3.5" />
            Temporary password for {resetResult.email} — copy it now, it won't be shown again
          </div>
          <div className="mt-2 flex items-center gap-2">
            <code className="block flex-1 break-all rounded-lg bg-white px-3 py-1.5 font-mono text-xs ring-1 ring-inset ring-amber-200">
              {resetResult.password}
            </code>
            <button className="btn-ghost px-2.5 py-1.5 text-xs" onClick={copyTemp}>
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "Copied" : "Copy"}
            </button>
            <button
              className="btn-ghost px-2.5 py-1.5 text-xs"
              onClick={() => setResetResult(null)}
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {users.isLoading && <div className="px-4 py-3 text-sm text-slate-400">Loading users…</div>}
      {users.data?.length === 0 && (
        <div className="px-4 py-3 text-sm text-slate-400">
          No users yet —{" "}
          <Link to={`/schools/${school.id}`} className="font-medium text-brand-600 hover:underline">
            add the first admin
          </Link>
          .
        </div>
      )}
      {users.data && users.data.length > 0 && (
        <ul className="divide-y divide-slate-100">
          {users.data.map((u) => (
            <li key={u.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
              <div className="min-w-0">
                <div className="truncate text-sm font-medium text-slate-800">
                  {u.full_name || u.email}
                </div>
                <div className="truncate font-mono text-xs text-slate-500">{u.email}</div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {!u.is_active && (
                  <span className="badge bg-red-50 text-red-600 ring-red-100">inactive</span>
                )}
                <span className="badge bg-brand-50 text-brand-700 ring-brand-100">
                  {ROLE_LABELS[u.role] ?? u.role}
                </span>
                <button
                  className="btn-ghost px-2.5 py-1.5 text-xs"
                  onClick={() => resetMut.mutate(u.id)}
                  disabled={resetMut.isPending}
                  title="Issue a new temporary password"
                >
                  <KeyRound className="h-3.5 w-3.5" />
                  Reset
                </button>
                {u.is_active ? (
                  <button
                    className="btn-ghost px-2.5 py-1.5 text-xs text-red-600 hover:bg-red-50"
                    onClick={() => activeMut.mutate({ userId: u.id, is_active: false })}
                    disabled={activeMut.isPending}
                    title="Deactivate this user"
                  >
                    <UserX className="h-3.5 w-3.5" />
                    Deactivate
                  </button>
                ) : (
                  <button
                    className="btn-ghost px-2.5 py-1.5 text-xs text-emerald-700 hover:bg-emerald-50"
                    onClick={() => activeMut.mutate({ userId: u.id, is_active: true })}
                    disabled={activeMut.isPending}
                    title="Reactivate this user"
                  >
                    <UserCheck className="h-3.5 w-3.5" />
                    Activate
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
