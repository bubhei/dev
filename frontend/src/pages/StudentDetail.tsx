import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Bell,
  BellOff,
  Mail,
  Phone,
  Plus,
  Smartphone,
  Star,
  Trash2,
  UserPlus,
  UsersRound,
  X,
} from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import ConfirmDialog from "@/components/ConfirmDialog";
import { errorMessage } from "@/lib/api";
import {
  getStudent,
  linkGuardian,
  listGuardians,
  listStudentGuardians,
  requestGuardianNotifyPayment,
  unlinkGuardian,
  updateGuardianLink,
} from "@/lib/endpoints";
import type { Guardian, StudentStatus } from "@/types";

const STATUS_STYLES: Record<StudentStatus, string> = {
  active: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  inactive: "bg-slate-100 text-slate-600 ring-slate-200",
  transferred: "bg-amber-50 text-amber-700 ring-amber-100",
  graduated: "bg-blue-50 text-blue-700 ring-blue-100",
};

export default function StudentDetail() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const todayStr = new Date().toISOString().slice(0, 10);

  const [guardianId, setGuardianId] = useState("");
  const [isPrimary, setIsPrimary] = useState(false);
  const [priority, setPriority] = useState(100);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const student = useQuery({ queryKey: ["student", id], queryFn: () => getStudent(id) });
  const guardians = useQuery({ queryKey: ["guardians"], queryFn: listGuardians });
  const links = useQuery({
    queryKey: ["student-guardians", id],
    queryFn: () => listStudentGuardians(id),
  });

  const guardianById = new Map<string, Guardian>(
    (guardians.data ?? []).map((g) => [g.id, g]),
  );
  const linkedIds = new Set((links.data ?? []).map((l) => l.guardian_id));
  const available = (guardians.data ?? []).filter((g) => !linkedIds.has(g.id));

  function invalidate() {
    qc.invalidateQueries({ queryKey: ["student-guardians", id] });
  }

  const link = useMutation({
    mutationFn: () =>
      linkGuardian(id, { guardian_id: guardianId, is_primary: isPrimary, priority }),
    onSuccess: () => {
      invalidate();
      setGuardianId("");
      setIsPrimary(false);
      setPriority(100);
      setError(null);
    },
    onError: (e) => setError(errorMessage(e, "Could not link guardian")),
  });

  const makePrimary = useMutation({
    mutationFn: (gid: string) => updateGuardianLink(id, gid, { is_primary: true }),
    onSuccess: invalidate,
    onError: (e) => setError(errorMessage(e, "Could not update guardian")),
  });

  const setPriorityMut = useMutation({
    mutationFn: (vars: { gid: string; priority: number }) =>
      updateGuardianLink(id, vars.gid, { priority: vars.priority }),
    onSuccess: invalidate,
    onError: (e) => setError(errorMessage(e, "Could not update priority")),
  });

  const notifyMut = useMutation({
    mutationFn: (vars: { gid: string; enabled: boolean; clear?: boolean }) =>
      updateGuardianLink(id, vars.gid, {
        notify_enabled: vars.enabled,
        ...(vars.clear ? { notify_until: null } : {}),
      }),
    onSuccess: invalidate,
    onError: (e) => setError(errorMessage(e, "Could not update notifications")),
  });

  const payMut = useMutation({
    mutationFn: (gid: string) => requestGuardianNotifyPayment(id, gid),
    onSuccess: (r) => {
      setError(null);
      if (r.status === "failed") {
        setNotice(`Could not start payment: ${r.failure_reason ?? "STK push failed"}`);
      } else {
        setNotice(
          `Payment request for KES ${r.amount_kes} sent to ${r.phone}. ` +
            "Alerts switch on automatically once the parent approves on their phone.",
        );
      }
    },
    onError: (e) => setError(errorMessage(e, "Could not request payment")),
  });

  const unlink = useMutation({
    mutationFn: (gid: string) => unlinkGuardian(id, gid),
    onSuccess: () => {
      invalidate();
      setConfirmUnlink(null);
    },
    onError: (e) => {
      setError(errorMessage(e, "Could not unlink guardian"));
      setConfirmUnlink(null);
    },
  });
  const [confirmUnlink, setConfirmUnlink] = useState<{ gid: string; name: string } | null>(null);

  const sortedLinks = [...(links.data ?? [])].sort((a, b) => a.priority - b.priority);

  return (
    <div className="space-y-6">
      <button
        onClick={() => navigate("/students")}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-brand-600"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to students
      </button>

      {/* Student header */}
      <div className="card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-400 to-brand-600 text-base font-bold text-white shadow-soft">
            {student.data?.full_name?.[0]?.toUpperCase() ?? "?"}
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-900">
              {student.isLoading ? "Loading…" : student.data?.full_name ?? "Student"}
            </h1>
            <p className="font-mono text-xs text-slate-500">
              {student.data?.admission_number}
            </p>
          </div>
        </div>
        {student.data && (
          <span className={`badge ${STATUS_STYLES[student.data.status]}`}>
            {student.data.status}
          </span>
        )}
      </div>

      {/* Guardians */}
      <div>
        <div className="mb-1 flex items-center gap-2">
          <UsersRound className="h-5 w-5 text-brand-600" />
          <h2 className="text-lg font-semibold text-slate-900">Guardians</h2>
          <span className="badge bg-slate-100 text-slate-500 ring-slate-200">
            {links.data?.length ?? 0}
          </span>
        </div>
        <p className="mb-3 text-xs text-slate-400">
          The primary guardian is notified free. Each additional guardian receives alerts only once
          enabled (a paid add-on).
        </p>

        {error && (
          <div className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100">
            {error}
          </div>
        )}
        {notice && (
          <div className="mb-4 flex items-start gap-2 rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-700 ring-1 ring-inset ring-brand-100">
            <Smartphone className="mt-0.5 h-4 w-4 shrink-0" />
            <span className="flex-1">{notice}</span>
            <button className="text-brand-500 hover:text-brand-700" onClick={() => setNotice(null)}>
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Linked guardians list */}
        <div className="card divide-y divide-slate-100">
          {links.isLoading && (
            <div className="px-5 py-6 text-center text-sm text-slate-400">Loading…</div>
          )}

          {!links.isLoading && sortedLinks.length === 0 && (
            <div className="px-5 py-10 text-center">
              <UsersRound className="mx-auto h-8 w-8 text-slate-300" />
              <p className="mt-2 text-sm text-slate-500">
                No guardians linked yet. Add one below so they receive attendance alerts.
              </p>
            </div>
          )}

          {sortedLinks.map((l) => {
            const g = guardianById.get(l.guardian_id);
            return (
              <div key={l.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-slate-800">
                      {g?.name ?? "Unknown guardian"}
                    </span>
                    {l.is_primary && (
                      <span className="badge bg-amber-50 text-amber-700 ring-amber-100">
                        <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                        Primary
                      </span>
                    )}
                    {(() => {
                      const paidActive =
                        !!l.notify_until && l.notify_until >= todayStr;
                      const expired = !!l.notify_until && l.notify_until < todayStr;
                      if (l.is_primary)
                        return (
                          <span className="badge bg-emerald-50 text-emerald-700 ring-emerald-100">
                            <Bell className="h-3 w-3" />
                            Notified · free
                          </span>
                        );
                      if (l.notify_enabled)
                        return (
                          <span className="badge bg-emerald-50 text-emerald-700 ring-emerald-100">
                            <Bell className="h-3 w-3" />
                            Notified · comp
                          </span>
                        );
                      if (paidActive)
                        return (
                          <span className="badge bg-emerald-50 text-emerald-700 ring-emerald-100">
                            <Bell className="h-3 w-3" />
                            Notified · until {l.notify_until}
                          </span>
                        );
                      if (expired)
                        return (
                          <span className="badge bg-amber-50 text-amber-700 ring-amber-100">
                            <BellOff className="h-3 w-3" />
                            Expired {l.notify_until}
                          </span>
                        );
                      return (
                        <span className="badge bg-slate-100 text-slate-500 ring-slate-200">
                          <BellOff className="h-3 w-3" />
                          Not notified
                        </span>
                      );
                    })()}
                    {g?.relationship && (
                      <span className="text-xs capitalize text-slate-400">{g.relationship}</span>
                    )}
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                    {g?.phone && (
                      <span className="inline-flex items-center gap-1">
                        <Phone className="h-3 w-3" />
                        {g.phone}
                      </span>
                    )}
                    {g?.email && (
                      <span className="inline-flex items-center gap-1">
                        <Mail className="h-3 w-3" />
                        {g.email}
                      </span>
                    )}
                    {g?.preferred_method && (
                      <span className="uppercase">via {g.preferred_method}</span>
                    )}
                  </div>
                </div>

                {/* Priority editor */}
                <label className="flex items-center gap-1.5 text-xs text-slate-500">
                  Priority
                  <input
                    type="number"
                    min={0}
                    defaultValue={l.priority}
                    className="input w-20 px-2 py-1 text-sm"
                    onBlur={(e) => {
                      const v = Number(e.target.value);
                      if (!Number.isNaN(v) && v !== l.priority) {
                        setPriorityMut.mutate({ gid: l.guardian_id, priority: v });
                      }
                    }}
                  />
                </label>

                <div className="flex items-center gap-2">
                  {!l.is_primary &&
                    (l.notify_enabled || (!!l.notify_until && l.notify_until >= todayStr) ? (
                      <button
                        className="btn-ghost px-2.5 py-1.5 text-xs"
                        onClick={() =>
                          notifyMut.mutate({ gid: l.guardian_id, enabled: false, clear: true })
                        }
                        disabled={notifyMut.isPending}
                        title="Stop notifying this guardian"
                      >
                        <BellOff className="h-3.5 w-3.5" />
                        Disable
                      </button>
                    ) : (
                      <>
                        <button
                          className="btn-primary px-2.5 py-1.5 text-xs"
                          onClick={() => payMut.mutate(l.guardian_id)}
                          disabled={payMut.isPending}
                          title="Send the parent an M-Pesa request to enable alerts"
                        >
                          <Smartphone className="h-3.5 w-3.5" />
                          {l.notify_until ? "Renew" : "Request payment"}
                        </button>
                        <button
                          className="btn-ghost px-2.5 py-1.5 text-xs"
                          onClick={() => notifyMut.mutate({ gid: l.guardian_id, enabled: true })}
                          disabled={notifyMut.isPending}
                          title="Enable manually without payment (admin override)"
                        >
                          <Bell className="h-3.5 w-3.5" />
                          Enable
                        </button>
                      </>
                    ))}
                  {!l.is_primary && (
                    <button
                      className="btn-ghost px-2.5 py-1.5 text-xs"
                      onClick={() => makePrimary.mutate(l.guardian_id)}
                      disabled={makePrimary.isPending}
                      title="Make primary contact"
                    >
                      <Star className="h-3.5 w-3.5" />
                      Make primary
                    </button>
                  )}
                  <button
                    className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-600"
                    onClick={() =>
                      setConfirmUnlink({
                        gid: l.guardian_id,
                        name: g?.name ?? "this guardian",
                      })
                    }
                    title="Unlink guardian"
                    aria-label="Unlink guardian"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {/* Link a guardian */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (guardianId) link.mutate();
          }}
          className="card mt-4 flex flex-wrap items-end gap-4 p-5"
        >
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
            <UserPlus className="h-4 w-4 text-brand-600" />
            Link a guardian
          </div>
          <div className="w-full" />

          <div className="grow sm:grow-0">
            <label className="label">Guardian</label>
            <select
              className="input sm:w-64"
              value={guardianId}
              onChange={(e) => setGuardianId(e.target.value)}
              required
            >
              <option value="">Select a guardian…</option>
              {available.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name} · {g.phone}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="label">Priority</label>
            <input
              type="number"
              min={0}
              className="input w-24"
              value={priority}
              onChange={(e) => setPriority(Number(e.target.value))}
            />
          </div>

          <label className="flex items-center gap-2 pb-2.5 text-sm text-slate-600">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              checked={isPrimary}
              onChange={(e) => setIsPrimary(e.target.checked)}
            />
            Set as primary
          </label>

          <button className="btn-primary" disabled={!guardianId || link.isPending}>
            <Plus className="h-4 w-4" />
            {link.isPending ? "Linking…" : "Link guardian"}
          </button>

          {available.length === 0 && (guardians.data?.length ?? 0) > 0 && (
            <p className="w-full text-xs text-slate-400">
              All existing guardians are already linked.
            </p>
          )}
          {(guardians.data?.length ?? 0) === 0 && (
            <p className="w-full text-xs text-slate-400">
              No guardians exist yet —{" "}
              <Link to="/guardians" className="font-medium text-brand-600 hover:underline">
                create one first
              </Link>
              .
            </p>
          )}
        </form>
      </div>

      <ConfirmDialog
        open={!!confirmUnlink}
        danger
        title="Unlink guardian?"
        message={
          <>
            <span className="font-medium">{confirmUnlink?.name}</span> will stop receiving this
            student's attendance alerts. You can re-link them later.
          </>
        }
        confirmLabel="Unlink"
        pending={unlink.isPending}
        onConfirm={() => confirmUnlink && unlink.mutate(confirmUnlink.gid)}
        onCancel={() => setConfirmUnlink(null)}
      />
    </div>
  );
}
