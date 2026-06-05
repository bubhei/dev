import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Building2,
  Check,
  Copy,
  Globe,
  KeyRound,
  ShieldAlert,
  UserCheck,
  UserPlus,
  Users,
  UserX,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";

import RolesManager from "@/components/RolesManager";
import { errorMessage } from "@/lib/api";
import {
  createSchoolAdmin,
  listRoles,
  listSchools,
  listSchoolUsers,
  resetUserPassword,
  updateSchoolUser,
} from "@/lib/endpoints";
import { useAuth } from "@/stores/auth";
import type { SchoolStatus } from "@/types";

const STATUS_STYLES: Record<SchoolStatus, string> = {
  active: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  inactive: "bg-slate-100 text-slate-600 ring-slate-200",
  suspended: "bg-red-50 text-red-700 ring-red-100",
};

const ASSIGNABLE_ROLES = [
  { slug: "school_admin", label: "School Admin" },
  { slug: "principal", label: "Principal" },
  { slug: "teacher", label: "Teacher" },
  { slug: "attendance_officer", label: "Attendance Officer" },
  { slug: "viewer", label: "Viewer" },
];

const ROLE_LABELS: Record<string, string> = Object.fromEntries(
  ASSIGNABLE_ROLES.map((r) => [r.slug, r.label]),
);

function randomPassword(): string {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";
  const values = new Uint32Array(14);
  crypto.getRandomValues(values);
  let out = "";
  for (const v of values) out += chars[v % chars.length];
  return out + "!9";
}

export default function SchoolDetail() {
  const { id = "" } = useParams();
  const [searchParams] = useSearchParams();
  const highlightId = searchParams.get("highlight");
  const navigate = useNavigate();
  const qc = useQueryClient();
  const currentUser = useAuth((s) => s.user);
  const isSuperAdmin = currentUser?.role === "super_admin";
  const highlightRef = useRef<HTMLTableRowElement | null>(null);

  const [showForm, setShowForm] = useState(false);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [roleSlug, setRoleSlug] = useState("school_admin");
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<string | null>(null);
  const [resetResult, setResetResult] = useState<{ email: string; password: string } | null>(null);
  const [copied, setCopied] = useState(false);

  const schools = useQuery({
    queryKey: ["schools"],
    queryFn: listSchools,
    enabled: isSuperAdmin,
  });
  const school = schools.data?.find((s) => s.id === id);

  const users = useQuery({
    queryKey: ["school-users", school?.subdomain],
    queryFn: () => listSchoolUsers(school!.subdomain),
    enabled: isSuperAdmin && !!school,
  });

  // The school's assignable roles = system templates + its custom roles (minus super_admin).
  const rolesQuery = useQuery({
    queryKey: ["school-roles", school?.subdomain],
    queryFn: () => listRoles(school!.subdomain),
    enabled: isSuperAdmin && !!school,
  });
  const roleOptions = (rolesQuery.data ?? [])
    .filter((r) => r.slug !== "super_admin")
    .map((r) => ({ slug: r.slug, label: r.name }));
  const effectiveRoles = roleOptions.length ? roleOptions : ASSIGNABLE_ROLES;
  const roleLabel = (slug: string) =>
    effectiveRoles.find((r) => r.slug === slug)?.label ?? ROLE_LABELS[slug] ?? slug;

  // When arriving from the cross-school user search, scroll the matched row in.
  useEffect(() => {
    if (highlightId && highlightRef.current) {
      highlightRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [highlightId, users.data]);

  const createAdmin = useMutation({
    mutationFn: () =>
      createSchoolAdmin(school!.subdomain, {
        email,
        password,
        full_name: fullName || undefined,
        role_slug: roleSlug,
      }),
    onSuccess: (u) => {
      qc.invalidateQueries({ queryKey: ["school-users", school!.subdomain] });
      setCreated(u.email);
      setError(null);
      setShowForm(false);
      setEmail("");
      setFullName("");
      setPassword("");
      setRoleSlug("school_admin");
    },
    onError: (e) => setError(errorMessage(e, "Could not create user")),
  });

  const resetMut = useMutation({
    mutationFn: (userId: string) => resetUserPassword(school!.subdomain, userId),
    onSuccess: (r) => {
      setResetResult({ email: r.email, password: r.temporary_password });
      setCopied(false);
      setError(null);
    },
    onError: (e) => setError(errorMessage(e, "Could not reset password")),
  });

  const updateMut = useMutation({
    mutationFn: (vars: { userId: string; is_active?: boolean; role_slug?: string }) =>
      updateSchoolUser(school!.subdomain, vars.userId, {
        is_active: vars.is_active,
        role_slug: vars.role_slug,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["school-users", school!.subdomain] });
      setError(null);
    },
    onError: (e) => setError(errorMessage(e, "Could not update user")),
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

  function openForm() {
    setShowForm(true);
    setCreated(null);
    setError(null);
    setPassword(randomPassword());
  }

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
      <button
        onClick={() => navigate("/schools")}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-brand-600"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to schools
      </button>

      {/* School header */}
      <div className="card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-400 to-brand-600 text-white shadow-soft">
            <Building2 className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-900">
              {schools.isLoading ? "Loading…" : school?.name ?? "School not found"}
            </h1>
            {school && (
              <p className="mt-0.5 inline-flex items-center gap-1 font-mono text-xs text-slate-500">
                <Globe className="h-3 w-3 text-slate-400" />
                {school.subdomain}
                <span className="ml-2 font-sans text-slate-400">· {school.timezone}</span>
              </p>
            )}
          </div>
        </div>
        {school && (
          <span className={`badge ${STATUS_STYLES[school.status]}`}>{school.status}</span>
        )}
      </div>

      {/* Success banner */}
      {created && (
        <div className="card animate-fade-in border-emerald-200 bg-emerald-50 p-4">
          <div className="flex items-start gap-3 text-sm text-emerald-800">
            <Check className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
            <p>
              User <span className="font-semibold">{created}</span> created. They can sign in using
              subdomain{" "}
              <code className="rounded bg-white px-1.5 py-0.5 font-mono text-xs ring-1 ring-inset ring-emerald-200">
                {school?.subdomain}
              </code>
              .
            </p>
            <button
              className="ml-auto text-emerald-600 hover:text-emerald-800"
              onClick={() => setCreated(null)}
              aria-label="Dismiss"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Temp-password (reset) banner — shown once */}
      {resetResult && (
        <div className="card animate-fade-in border-amber-200 bg-amber-50 p-4">
          <div className="flex items-center gap-2 text-amber-800">
            <KeyRound className="h-4 w-4" />
            <p className="text-sm font-semibold">
              Temporary password for {resetResult.email} — copy it now, it won't be shown again
            </p>
          </div>
          <div className="mt-3 flex items-center gap-2">
            <code className="block flex-1 break-all rounded-lg bg-white px-3 py-2 font-mono text-xs ring-1 ring-inset ring-amber-200">
              {resetResult.password}
            </code>
            <button className="btn-ghost shrink-0" onClick={copyTemp} title="Copy">
              {copied ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <p className="mt-2 text-xs text-amber-700">
            The user must set their own password at next login.
          </p>
          <button className="btn-ghost mt-3" onClick={() => setResetResult(null)}>
            Dismiss
          </button>
        </div>
      )}

      {/* Users */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-brand-600" />
            <h2 className="text-lg font-semibold text-slate-900">Users</h2>
            <span className="badge bg-slate-100 text-slate-500 ring-slate-200">
              {users.data?.length ?? 0}
            </span>
          </div>
          {school &&
            (showForm ? (
              <button className="btn-ghost" onClick={() => setShowForm(false)}>
                <X className="h-4 w-4" />
                Cancel
              </button>
            ) : (
              <button className="btn-primary" onClick={openForm}>
                <UserPlus className="h-4 w-4" />
                Add user
              </button>
            ))}
        </div>

        {/* Add-user form */}
        {showForm && school && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createAdmin.mutate();
            }}
            className="card animate-fade-in mb-4 border-brand-200 p-5"
          >
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="label">Email</label>
                <input
                  className="input"
                  type="email"
                  placeholder={`admin@${school.subdomain}.ac.ke`}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="label">Full name</label>
                <input
                  className="input"
                  placeholder="Jane Mwangi"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
              <div>
                <label className="label">Temporary password</label>
                <div className="flex gap-2">
                  <input
                    className="input font-mono text-sm"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    minLength={8}
                    required
                  />
                  <button
                    type="button"
                    className="btn-ghost shrink-0"
                    onClick={() => setPassword(randomPassword())}
                    title="Generate"
                  >
                    Generate
                  </button>
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  Share securely; the user should change it on first login.
                </p>
              </div>
              <div>
                <label className="label">Role</label>
                <select
                  className="input"
                  value={roleSlug}
                  onChange={(e) => setRoleSlug(e.target.value)}
                >
                  {effectiveRoles.map((r) => (
                    <option key={r.slug} value={r.slug}>
                      {r.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            {error && (
              <div className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100">
                {error}
              </div>
            )}
            <div className="mt-4">
              <button className="btn-primary" disabled={createAdmin.isPending}>
                <UserPlus className="h-4 w-4" />
                {createAdmin.isPending ? "Creating…" : "Create user"}
              </button>
            </div>
          </form>
        )}

        {/* Users table */}
        <div className="card overflow-hidden">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Role</th>
                <th>2FA</th>
                <th>Status</th>
                <th className="w-56" />
              </tr>
            </thead>
            <tbody>
              {users.isLoading && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                    Loading…
                  </td>
                </tr>
              )}
              {users.isError && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-red-600">
                    {errorMessage(users.error, "Failed to load users")}
                  </td>
                </tr>
              )}
              {users.data?.map((u) => {
                const isSelf = u.id === currentUser?.id;
                const isHighlighted = u.id === highlightId;
                return (
                <tr
                  key={u.id}
                  ref={isHighlighted ? highlightRef : undefined}
                  className={
                    isHighlighted
                      ? "bg-brand-50/70 ring-2 ring-inset ring-brand-300"
                      : undefined
                  }
                >
                  <td className="font-medium text-slate-800">{u.full_name || "—"}</td>
                  <td className="font-mono text-xs text-slate-600">{u.email}</td>
                  <td>
                    <select
                      className="input w-44 px-2 py-1 text-xs"
                      value={u.role}
                      disabled={isSelf || updateMut.isPending}
                      onChange={(e) =>
                        updateMut.mutate({ userId: u.id, role_slug: e.target.value })
                      }
                    >
                      {effectiveRoles.map((r) => (
                        <option key={r.slug} value={r.slug}>
                          {r.label}
                        </option>
                      ))}
                      {!effectiveRoles.some((r) => r.slug === u.role) && (
                        <option value={u.role}>{roleLabel(u.role)}</option>
                      )}
                    </select>
                  </td>
                  <td className="text-slate-500">{u.totp_enabled ? "On" : "Off"}</td>
                  <td>
                    {u.must_change_password ? (
                      <span className="badge bg-amber-50 text-amber-700 ring-amber-100">
                        must reset
                      </span>
                    ) : (
                      <span
                        className={`badge ${
                          u.is_active
                            ? "bg-emerald-50 text-emerald-700 ring-emerald-100"
                            : "bg-slate-100 text-slate-500 ring-slate-200"
                        }`}
                      >
                        {u.is_active ? "active" : "inactive"}
                      </span>
                    )}
                  </td>
                  <td>
                    <div className="flex items-center justify-end gap-2">
                      <button
                        className="btn-ghost px-2.5 py-1.5 text-xs"
                        onClick={() => resetMut.mutate(u.id)}
                        disabled={resetMut.isPending}
                        title="Issue a new temporary password"
                      >
                        <KeyRound className="h-3.5 w-3.5" />
                        Reset
                      </button>
                      {isSelf ? (
                        <span className="text-xs text-slate-400">you</span>
                      ) : u.is_active ? (
                        <button
                          className="btn-ghost px-2.5 py-1.5 text-xs text-red-600 hover:bg-red-50"
                          onClick={() => updateMut.mutate({ userId: u.id, is_active: false })}
                          disabled={updateMut.isPending}
                          title="Deactivate this user"
                        >
                          <UserX className="h-3.5 w-3.5" />
                          Deactivate
                        </button>
                      ) : (
                        <button
                          className="btn-ghost px-2.5 py-1.5 text-xs text-emerald-700 hover:bg-emerald-50"
                          onClick={() => updateMut.mutate({ userId: u.id, is_active: true })}
                          disabled={updateMut.isPending}
                          title="Reactivate this user"
                        >
                          <UserCheck className="h-3.5 w-3.5" />
                          Activate
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
                );
              })}
              {users.data && users.data.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                    No users yet — add the school's first admin above.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Roles & permissions for this school (super admin: manage roles + the pool) */}
      {school && (
        <div className="border-t border-slate-200 pt-6">
          <RolesManager subdomain={school.subdomain} canManagePool />
        </div>
      )}
    </div>
  );
}
