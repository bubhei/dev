import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { errorMessage } from "@/lib/api";
import {
  createSchoolLevel,
  deleteSchoolLevel,
  listSchoolLevels,
  updateSchoolLevel,
} from "@/lib/endpoints";
import type { SchoolLevel } from "@/types";

const QK = ["school-levels"];

function LevelModal({
  existing,
  onClose,
}: {
  existing: SchoolLevel | null;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const [name, setName] = useState(existing?.name ?? "");
  const [description, setDescription] = useState(existing?.description ?? "");
  const [err, setErr] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () =>
      existing
        ? updateSchoolLevel(existing.id, { name: name.trim(), description: description.trim() || null })
        : createSchoolLevel({ name: name.trim(), description: description.trim() || null }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: QK }); onClose(); },
    onError: (e) => setErr(errorMessage(e)),
  });

  const fieldCls =
    "w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent";

  return (
    <div
      className="fixed inset-0 z-30 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm"
      onClick={() => !save.isPending && onClose()}
    >
      <div
        className="card w-full max-w-md animate-fade-in-up p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 className="text-lg font-semibold text-slate-900">
          {existing ? "Edit level" : "New level"}
        </h2>

        <form
          onSubmit={(e) => { e.preventDefault(); setErr(null); save.mutate(); }}
          className="mt-5 space-y-4"
        >
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">Name</label>
            <input
              className={fieldCls}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Primary"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">
              Description <span className="text-slate-400">(optional)</span>
            </label>
            <input
              className={fieldCls}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short description"
            />
          </div>

          {err && <p className="text-sm text-red-600">{err}</p>}

          <div className="flex gap-3 pt-1">
            <button
              type="button"
              className="btn-ghost flex-1"
              onClick={onClose}
              disabled={save.isPending}
            >
              Cancel
            </button>
            <button type="submit" className="btn-primary flex-1" disabled={save.isPending}>
              {save.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : "Save"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function SchoolLevels() {
  const qc = useQueryClient();
  const { data: levels, isLoading, error } = useQuery({
    queryKey: QK,
    queryFn: listSchoolLevels,
  });
  const [modal, setModal] = useState<{ open: boolean; level: SchoolLevel | null }>({
    open: false,
    level: null,
  });
  const [deleteErr, setDeleteErr] = useState<string | null>(null);

  const toggle = useMutation({
    mutationFn: (l: SchoolLevel) =>
      updateSchoolLevel(l.id, { is_active: !l.is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: QK }),
    onError: (e) => setDeleteErr(errorMessage(e)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteSchoolLevel(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: QK }),
    onError: (e) => setDeleteErr(errorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">School levels</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage the level categories available when registering a client (e.g. Primary, Secondary).
          </p>
        </div>
        <button
          className="btn-primary gap-2"
          onClick={() => setModal({ open: true, level: null })}
        >
          <Plus className="h-4 w-4" />
          Add level
        </button>
      </div>

      {deleteErr && (
        <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-inset ring-red-100">
          {deleteErr}
        </div>
      )}

      <div className="card overflow-hidden">
        {isLoading ? (
          <div className="flex justify-center py-12">
            <Loader2 className="h-6 w-6 animate-spin text-brand-500" />
          </div>
        ) : error ? (
          <div className="py-12 text-center text-sm text-red-500">
            {errorMessage(error, "Failed to load levels.")}
          </div>
        ) : !levels?.length ? (
          <div className="py-12 text-center text-sm text-slate-400">
            No levels yet. Add one to get started.
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <th className="py-3 pl-4 pr-3 text-left">Name</th>
                <th className="px-3 py-3 text-left">Description</th>
                <th className="px-3 py-3 text-left">Status</th>
                <th className="py-3 pl-3 pr-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {levels.map((l) => (
                <tr key={l.id} className="border-b border-slate-100 last:border-0">
                  <td className="py-3 pl-4 pr-3 font-medium text-slate-900">{l.name}</td>
                  <td className="px-3 py-3 text-slate-500">{l.description ?? "—"}</td>
                  <td className="px-3 py-3">
                    <button
                      onClick={() => toggle.mutate(l)}
                      className={`badge cursor-pointer transition-opacity hover:opacity-75 ${
                        l.is_active
                          ? "bg-emerald-50 text-emerald-700 ring-emerald-100"
                          : "bg-slate-100 text-slate-500 ring-slate-200"
                      }`}
                    >
                      {l.is_active ? "Active" : "Inactive"}
                    </button>
                  </td>
                  <td className="py-3 pl-3 pr-4 text-right">
                    <div className="flex items-center justify-end gap-1">
                      <button
                        className="rounded p-1.5 text-slate-400 hover:bg-slate-100 hover:text-brand-600"
                        onClick={() => setModal({ open: true, level: l })}
                        title="Edit"
                      >
                        <Pencil className="h-4 w-4" />
                      </button>
                      <button
                        className="rounded p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        onClick={() => {
                          if (confirm(`Delete "${l.name}"? Schools using it will lose their level.`))
                            remove.mutate(l.id);
                        }}
                        title="Delete"
                        disabled={remove.isPending}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {modal.open && (
        <LevelModal
          existing={modal.level}
          onClose={() => setModal({ open: false, level: null })}
        />
      )}
    </div>
  );
}
