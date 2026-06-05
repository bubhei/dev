import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, Pencil, Plus, Shield, SlidersHorizontal, Trash2, X } from "lucide-react";
import { useMemo, useState } from "react";

import ConfirmDialog from "@/components/ConfirmDialog";
import { errorMessage } from "@/lib/api";
import {
  createRole,
  deleteRole,
  getAllowedPermissions,
  listPermissions,
  listRoles,
  setAllowedPermissions,
  updateRole,
} from "@/lib/endpoints";
import { useAuth } from "@/stores/auth";
import type { Permission } from "@/types";

type Draft = { id: string | null; name: string; perms: Set<string> };

function groupPermissions(perms: Permission[]) {
  const groups = new Map<string, Permission[]>();
  for (const p of perms) {
    const area = p.code.split(":")[0];
    if (!groups.has(area)) groups.set(area, []);
    groups.get(area)!.push(p);
  }
  return [...groups.entries()];
}

/**
 * Manage a tenant's roles. `subdomain` targets a specific school (super admin);
 * omit it for the current school admin. `canManagePool` shows the super-admin
 * "allowed permissions" editor.
 */
export default function RolesManager({
  subdomain,
  canManagePool = false,
}: {
  subdomain?: string;
  canManagePool?: boolean;
}) {
  const qc = useQueryClient();
  const user = useAuth((s) => s.user);
  const canManage = user?.permissions?.includes("roles:manage") ?? false;
  const scope = subdomain ?? "self";

  const roles = useQuery({ queryKey: ["roles", scope], queryFn: () => listRoles(subdomain) });
  const permissions = useQuery({
    queryKey: ["permissions", scope],
    queryFn: () => listPermissions(subdomain),
  });
  const pool = useQuery({
    queryKey: ["allowed-permissions", scope],
    queryFn: () => getAllowedPermissions(subdomain),
  });

  const allowedSet = pool.data?.restricted ? new Set(pool.data.allowed) : null;
  const grouped = useMemo(() => groupPermissions(permissions.data ?? []), [permissions.data]);
  // In the role editor, restrict the menu to the school's allowed pool.
  const roleEditorGroups = useMemo(
    () =>
      allowedSet
        ? grouped
            .map(([area, ps]) => [area, ps.filter((p) => allowedSet.has(p.code))] as const)
            .filter(([, ps]) => ps.length)
        : grouped,
    [grouped, allowedSet],
  );

  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmRole, setConfirmRole] = useState<{ id: string; name: string } | null>(null);

  const save = useMutation({
    mutationFn: () => {
      const payload = { name: draft!.name, permissions: [...draft!.perms] };
      return draft!.id
        ? updateRole(draft!.id, payload, subdomain)
        : createRole(payload, subdomain);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["roles", scope] });
      setDraft(null);
      setError(null);
    },
    onError: (e) => setError(errorMessage(e, "Could not save role")),
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteRole(id, subdomain),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["roles", scope] });
      setConfirmRole(null);
    },
    onError: (e) => {
      setError(errorMessage(e, "Could not delete role"));
      setConfirmRole(null);
    },
  });

  function togglePerm(code: string) {
    setDraft((d) => {
      if (!d) return d;
      const perms = new Set(d.perms);
      perms.has(code) ? perms.delete(code) : perms.add(code);
      return { ...d, perms };
    });
  }

  return (
    <div className="space-y-4">
      {canManagePool && <PoolEditor subdomain={subdomain} scope={scope} permissions={grouped} />}

      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Shield className="h-5 w-5 text-brand-600" />
          <h2 className="text-lg font-semibold text-slate-900">Roles</h2>
          {allowedSet && (
            <span className="badge bg-amber-50 text-amber-700 ring-amber-100">
              <Lock className="h-3 w-3" />
              {allowedSet.size} permissions allowed
            </span>
          )}
        </div>
        {canManage && (
          <button
            className="btn-primary"
            onClick={
              draft ? () => setDraft(null) : () => setDraft({ id: null, name: "", perms: new Set() })
            }
          >
            {draft ? <X className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
            {draft ? "Cancel" : "New role"}
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100">
          {error}
        </div>
      )}

      {draft && (
        <form
          className="card animate-fade-in space-y-4 p-5"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <div className="max-w-sm">
            <label className="label">Role name</label>
            <input
              className="input"
              placeholder="e.g. Gate Marshal"
              value={draft.name}
              onChange={(e) => setDraft({ ...draft, name: e.target.value })}
              required
            />
          </div>
          <div>
            <div className="mb-2 text-sm font-medium text-slate-700">
              Permissions{" "}
              <span className="font-normal text-slate-400">({draft.perms.size} selected)</span>
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {roleEditorGroups.map(([area, perms]) => (
                <div key={area} className="rounded-xl border border-slate-200 p-3">
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    {area}
                  </div>
                  <div className="space-y-1.5">
                    {perms.map((p) => (
                      <label
                        key={p.code}
                        className="flex cursor-pointer items-start gap-2 text-sm text-slate-600"
                        title={p.code}
                      >
                        <input
                          type="checkbox"
                          className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                          checked={draft.perms.has(p.code)}
                          onChange={() => togglePerm(p.code)}
                        />
                        <span>{p.description}</span>
                      </label>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
          <button className="btn-primary" disabled={save.isPending || !draft.name.trim()}>
            {save.isPending ? "Saving…" : draft.id ? "Save changes" : "Create role"}
          </button>
        </form>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {roles.isLoading && <div className="text-sm text-slate-400">Loading roles…</div>}
        {roles.data?.map((r) => (
          <div key={r.id} className="card flex flex-col p-5">
            <div className="flex items-center gap-2">
              <Shield className="h-5 w-5 text-brand-600" />
              <span className="font-semibold text-slate-900">{r.name}</span>
            </div>
            <div className="mt-3 flex flex-wrap gap-1">
              {r.permissions.length === 0 && (
                <span className="text-xs text-slate-400">No permissions</span>
              )}
              {r.permissions.slice(0, 8).map((c) => (
                <span
                  key={c}
                  className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600"
                >
                  {c}
                </span>
              ))}
              {r.permissions.length > 8 && (
                <span className="px-1.5 py-0.5 text-[11px] text-slate-400">
                  +{r.permissions.length - 8} more
                </span>
              )}
            </div>
            {canManage && (
              <div className="mt-4 flex items-center gap-2 border-t border-slate-100 pt-3">
                <button
                  className="btn-ghost px-2.5 py-1.5 text-xs"
                  onClick={() =>
                    setDraft({ id: r.id, name: r.name, perms: new Set(r.permissions) })
                  }
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Edit
                </button>
                <button
                  className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-600"
                  onClick={() => setConfirmRole({ id: r.id, name: r.name })}
                  title="Delete role"
                  aria-label="Delete role"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      <ConfirmDialog
        open={!!confirmRole}
        danger
        title="Delete role?"
        message={
          <>
            This permanently deletes the <span className="font-medium">{confirmRole?.name}</span>{" "}
            role. Users must be reassigned first.
          </>
        }
        confirmLabel="Delete role"
        pending={remove.isPending}
        onConfirm={() => confirmRole && remove.mutate(confirmRole.id)}
        onCancel={() => setConfirmRole(null)}
      />
    </div>
  );
}

/** Super-admin editor for a school's allowed-permissions pool. */
function PoolEditor({
  subdomain,
  scope,
  permissions,
}: {
  subdomain?: string;
  scope: string;
  permissions: [string, Permission[]][];
}) {
  const qc = useQueryClient();
  const pool = useQuery({
    queryKey: ["allowed-permissions", scope],
    queryFn: () => getAllowedPermissions(subdomain),
  });
  const [open, setOpen] = useState(false);
  const [restricted, setRestricted] = useState(false);
  const [allowed, setAllowed] = useState<Set<string>>(new Set());

  function beginEdit() {
    setRestricted(pool.data?.restricted ?? false);
    setAllowed(new Set(pool.data?.allowed ?? []));
    setOpen(true);
  }

  const save = useMutation({
    mutationFn: () =>
      setAllowedPermissions({ restricted, allowed: [...allowed] }, subdomain),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["allowed-permissions", scope] });
      qc.invalidateQueries({ queryKey: ["roles", scope] });
      setOpen(false);
    },
  });

  return (
    <div className="card p-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-5 w-5 text-brand-600" />
          <h3 className="text-sm font-semibold text-slate-900">Allowed permissions (platform)</h3>
        </div>
        {!open ? (
          <button className="btn-ghost" onClick={beginEdit}>
            <Pencil className="h-4 w-4" />
            Edit
          </button>
        ) : (
          <button className="btn-ghost" onClick={() => setOpen(false)}>
            <X className="h-4 w-4" />
            Cancel
          </button>
        )}
      </div>
      <p className="mt-1 text-xs text-slate-500">
        {pool.data?.restricted
          ? `This school is restricted to ${pool.data.allowed.length} permission(s); its admins can only assign roles within that set.`
          : "This school is unrestricted — its admins can assign any permission."}
      </p>

      {open && (
        <div className="mt-4 space-y-4">
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              checked={restricted}
              onChange={(e) => setRestricted(e.target.checked)}
            />
            Restrict this school to specific permissions
          </label>

          {restricted && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {permissions.map(([area, perms]) => (
                <div key={area} className="rounded-xl border border-slate-200 p-3">
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    {area}
                  </div>
                  <div className="space-y-1.5">
                    {perms.map((p) => (
                      <label
                        key={p.code}
                        className="flex cursor-pointer items-start gap-2 text-sm text-slate-600"
                        title={p.code}
                      >
                        <input
                          type="checkbox"
                          className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                          checked={allowed.has(p.code)}
                          onChange={() =>
                            setAllowed((prev) => {
                              const next = new Set(prev);
                              next.has(p.code) ? next.delete(p.code) : next.add(p.code);
                              return next;
                            })
                          }
                        />
                        <span>{p.description}</span>
                      </label>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}

          <button className="btn-primary" onClick={() => save.mutate()} disabled={save.isPending}>
            {save.isPending ? "Saving…" : "Save allowed permissions"}
          </button>
        </div>
      )}
    </div>
  );
}
