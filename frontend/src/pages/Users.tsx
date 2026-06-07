import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, MoreVertical, Plus, RotateCcw, UserCheck, UserX } from "lucide-react";
import { useState } from "react";

import { api, errorMessage } from "@/lib/api";
import { listRoles } from "@/lib/endpoints";
import { useBranding } from "@/stores/branding";
import { useAuth } from "@/stores/auth";
import type { User } from "@/types";

interface CreateUserPayload {
  email: string;
  full_name: string;
  role_slug: string;
}

function useSchoolUsers() {
  return useQuery<User[]>({
    queryKey: ["school-users"],
    queryFn: async () => {
      const { data } = await api.get<User[]>("/users");
      return data;
    },
  });
}

function roleBadgeClass(role: string): string {
  if (role === "school_admin") return "badge bg-indigo-50 text-indigo-700 ring-indigo-100";
  if (role === "principal") return "badge bg-violet-50 text-violet-700 ring-violet-100";
  if (role === "teacher") return "badge bg-emerald-50 text-emerald-700 ring-emerald-100";
  return "badge bg-slate-100 text-slate-600 ring-slate-200";
}

function InviteModal({
  onClose,
  subdomain,
}: {
  onClose: () => void;
  subdomain: string;
}) {
  const qc = useQueryClient();
  const { branding } = useBranding();
  const roles = useQuery({ queryKey: ["roles", subdomain], queryFn: () => listRoles() });

  const [form, setForm] = useState({ email: "", full_name: "", role_slug: "" });
  const [err, setErr] = useState<string | null>(null);

  const invite = useMutation({
    mutationFn: async (payload: CreateUserPayload) => {
      const { data } = await api.post<User>("/users", payload);
      return data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["school-users"] });
      onClose();
    },
    onError: (e) => setErr(errorMessage(e)),
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    if (!form.role_slug) { setErr("Please select a role."); return; }
    invite.mutate(form);
  }

  const fieldCls = "w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent";

  return (
    <div
      className="fixed inset-0 z-30 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm"
      onClick={() => !invite.isPending && onClose()}
    >
      <div
        className="card w-full max-w-md animate-fade-in-up p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 className="text-lg font-semibold text-slate-900">Invite user</h2>
        <p className="mt-1 text-sm text-slate-500">
          An invite email will be sent via {branding.name} SSO.
        </p>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">Full name</label>
            <input
              className={fieldCls}
              value={form.full_name}
              onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))}
              placeholder="Jane Smith"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">Email address</label>
            <input
              type="email"
              className={fieldCls}
              value={form.email}
              onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
              placeholder="jane@school.edu"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">Role</label>
            {roles.isLoading ? (
              <div className="h-9 skeleton rounded-lg" />
            ) : (
              <select
                className={fieldCls}
                value={form.role_slug}
                onChange={(e) => setForm((f) => ({ ...f, role_slug: e.target.value }))}
              >
                <option value="">Select a role…</option>
                {roles.data?.filter((r) => r.slug !== "super_admin").map((r) => (
                  <option key={r.slug} value={r.slug}>{r.name}</option>
                ))}
              </select>
            )}
          </div>

          {err && <p className="text-sm text-red-600">{err}</p>}

          <div className="flex gap-3 pt-1">
            <button
              type="button"
              className="btn-ghost flex-1"
              onClick={onClose}
              disabled={invite.isPending}
            >
              Cancel
            </button>
            <button type="submit" className="btn-primary flex-1" disabled={invite.isPending}>
              {invite.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : "Send invite"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function UserRow({ user, isAdmin }: { user: User; isAdmin: boolean }) {
  const qc = useQueryClient();
  const [menuOpen, setMenuOpen] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const toggle = useMutation({
    mutationFn: async () => {
      const { data } = await api.patch<User>(`/users/${user.id}`, {
        is_active: !user.is_active,
      });
      return data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["school-users"] }),
    onError: (e) => setErr(errorMessage(e)),
  });

  const resetPwd = useMutation({
    mutationFn: async () => {
      await api.post(`/users/${user.id}/reset-password`, {});
    },
    onSuccess: () => { setMenuOpen(false); },
    onError: (e) => setErr(errorMessage(e)),
  });

  return (
    <tr className="border-b border-slate-100 last:border-0">
      <td className="py-3 pl-4 pr-3">
        <div className="font-medium text-slate-900">{user.full_name || "—"}</div>
        <div className="text-xs text-slate-400">{user.email}</div>
      </td>
      <td className="px-3 py-3">
        <span className={roleBadgeClass(user.role)}>
          {user.role.replace(/_/g, " ")}
        </span>
      </td>
      <td className="px-3 py-3">
        <span
          className={`badge ${
            user.is_active
              ? "bg-emerald-50 text-emerald-700 ring-emerald-100"
              : "bg-slate-100 text-slate-500 ring-slate-200"
          }`}
        >
          {user.is_active ? "Active" : "Inactive"}
        </span>
      </td>
      {isAdmin && (
        <td className="py-3 pl-3 pr-4 text-right">
          <div className="relative inline-block">
            <button
              className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              onClick={() => setMenuOpen((o) => !o)}
            >
              <MoreVertical className="h-4 w-4" />
            </button>
            {menuOpen && (
              <div
                className="absolute right-0 top-7 z-10 min-w-[160px] rounded-xl border border-slate-200 bg-white py-1 shadow-lift"
                onMouseLeave={() => setMenuOpen(false)}
              >
                <button
                  className="flex w-full items-center gap-2 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
                  onClick={() => { setMenuOpen(false); toggle.mutate(); }}
                  disabled={toggle.isPending}
                >
                  {user.is_active ? (
                    <><UserX className="h-4 w-4 text-red-400" /> Deactivate</>
                  ) : (
                    <><UserCheck className="h-4 w-4 text-emerald-500" /> Activate</>
                  )}
                </button>
                <button
                  className="flex w-full items-center gap-2 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
                  onClick={() => resetPwd.mutate()}
                  disabled={resetPwd.isPending}
                >
                  <RotateCcw className="h-4 w-4 text-brand-500" />
                  {resetPwd.isPending ? "Sending…" : "Resend invite"}
                </button>
              </div>
            )}
          </div>
          {err && <p className="mt-1 text-xs text-red-500">{err}</p>}
        </td>
      )}
    </tr>
  );
}

export default function Users() {
  const { data: users, isLoading, error } = useSchoolUsers();
  const { branding } = useBranding();
  const currentUser = useAuth((s) => s.user);
  const [showInvite, setShowInvite] = useState(false);

  const isAdmin = currentUser?.role === "school_admin";

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Users</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage staff accounts for {branding.name}.
          </p>
        </div>
        {isAdmin && (
          <button className="btn-primary gap-2" onClick={() => setShowInvite(true)}>
            <Plus className="h-4 w-4" />
            Invite user
          </button>
        )}
      </div>

      <div className="card overflow-hidden">
        {isLoading ? (
          <div className="flex justify-center py-12">
            <Loader2 className="h-6 w-6 animate-spin text-brand-500" />
          </div>
        ) : error ? (
          <div className="py-12 text-center text-sm text-red-500">
            {errorMessage(error, "Failed to load users.")}
          </div>
        ) : !users?.length ? (
          <div className="py-12 text-center text-sm text-slate-400">
            No users found. {isAdmin && "Invite someone to get started."}
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <th className="py-3 pl-4 pr-3 text-left">User</th>
                <th className="px-3 py-3 text-left">Role</th>
                <th className="px-3 py-3 text-left">Status</th>
                {isAdmin && <th className="py-3 pl-3 pr-4 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <UserRow key={u.id} user={u} isAdmin={isAdmin} />
              ))}
            </tbody>
          </table>
        )}
      </div>

      {showInvite && (
        <InviteModal
          onClose={() => setShowInvite(false)}
          subdomain={branding.subdomain}
        />
      )}
    </div>
  );
}
