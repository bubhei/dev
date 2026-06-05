import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Layers, Pencil, X } from "lucide-react";
import { useMemo, useState } from "react";

import { errorMessage } from "@/lib/api";
import { listRoleTemplates, listTemplatePermissions, updateRoleTemplate } from "@/lib/endpoints";
import type { Permission } from "@/types";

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
 * Super-admin editor for the global role templates — the default permissions a
 * brand-new school is seeded with. Editing here does not change existing schools.
 */
export default function RoleTemplatesEditor() {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [perms, setPerms] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);

  const templates = useQuery({
    queryKey: ["role-templates"],
    queryFn: listRoleTemplates,
    enabled: open,
  });
  const permissions = useQuery({
    queryKey: ["template-permissions"],
    queryFn: listTemplatePermissions,
    enabled: open,
  });
  const grouped = useMemo(() => groupPermissions(permissions.data ?? []), [permissions.data]);

  const save = useMutation({
    mutationFn: () => updateRoleTemplate(editId!, [...perms]),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["role-templates"] });
      setEditId(null);
      setError(null);
    },
    onError: (e) => setError(errorMessage(e, "Could not save template")),
  });

  return (
    <div className="card overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-3 px-5 py-4 text-left transition-colors hover:bg-slate-50"
        aria-expanded={open}
      >
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600 ring-1 ring-inset ring-brand-100">
          <Layers className="h-5 w-5" />
        </span>
        <span className="flex-1">
          <span className="block text-sm font-semibold text-slate-900">
            Default role templates
          </span>
          <span className="block text-xs text-slate-500">
            The roles &amp; permissions every new school starts with
          </span>
        </span>
        <ChevronDown
          className={`h-5 w-5 shrink-0 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`}
        />
      </button>

      {open && (
        <div className="animate-fade-in border-t border-slate-100 p-5">
          {error && (
            <div className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100">
              {error}
            </div>
          )}

          {editId ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                save.mutate();
              }}
              className="space-y-4"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-slate-700">
                  Editing template ·{" "}
                  {templates.data?.find((t) => t.id === editId)?.name}{" "}
                  <span className="font-normal text-slate-400">({perms.size} permissions)</span>
                </span>
                <button type="button" className="btn-ghost" onClick={() => setEditId(null)}>
                  <X className="h-4 w-4" />
                  Cancel
                </button>
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {grouped.map(([area, ps]) => (
                  <div key={area} className="rounded-xl border border-slate-200 p-3">
                    <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      {area}
                    </div>
                    <div className="space-y-1.5">
                      {ps.map((p) => (
                        <label
                          key={p.code}
                          className="flex cursor-pointer items-start gap-2 text-sm text-slate-600"
                          title={p.code}
                        >
                          <input
                            type="checkbox"
                            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                            checked={perms.has(p.code)}
                            onChange={() =>
                              setPerms((prev) => {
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
              <button className="btn-primary" disabled={save.isPending}>
                {save.isPending ? "Saving…" : "Save template"}
              </button>
            </form>
          ) : (
            <div className="divide-y divide-slate-100">
              {templates.isLoading && (
                <div className="py-3 text-sm text-slate-400">Loading templates…</div>
              )}
              {templates.data?.map((t) => (
                <div key={t.id} className="flex items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-800">{t.name}</div>
                    <div className="text-xs text-slate-400">{t.permissions.length} permissions</div>
                  </div>
                  <button
                    className="btn-ghost px-2.5 py-1.5 text-xs"
                    onClick={() => {
                      setEditId(t.id);
                      setPerms(new Set(t.permissions));
                      setError(null);
                    }}
                  >
                    <Pencil className="h-3.5 w-3.5" />
                    Edit
                  </button>
                </div>
              ))}
            </div>
          )}
          <p className="mt-4 text-xs text-slate-400">
            Changes apply to schools created from now on; existing schools keep their own roles.
          </p>
        </div>
      )}
    </div>
  );
}
