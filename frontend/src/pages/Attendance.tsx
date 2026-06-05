import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarCheck, Plus, RefreshCw, Zap } from "lucide-react";
import { useState } from "react";

import { errorMessage } from "@/lib/api";
import {
  attendanceSummary,
  createSession,
  listAttendanceLogs,
  listSessions,
  listStudents,
  manualAttendance,
  processEvents,
  sweep,
} from "@/lib/endpoints";
import type { AttendanceStatus } from "@/types";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const STATUS_STYLES: Record<AttendanceStatus, string> = {
  present: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  late: "bg-amber-50 text-amber-700 ring-amber-100",
  absent: "bg-red-50 text-red-700 ring-red-100",
  excused: "bg-blue-50 text-blue-700 ring-blue-100",
};
const SUMMARY_ACCENTS: Record<string, string> = {
  present: "text-emerald-600",
  late: "text-amber-600",
  absent: "text-red-600",
  excused: "text-blue-600",
  total: "text-slate-900",
};

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function Attendance() {
  const qc = useQueryClient();
  const [sessionId, setSessionId] = useState("");
  const [date, setDate] = useState(todayIso());
  const [msg, setMsg] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const sessions = useQuery({ queryKey: ["sessions"], queryFn: listSessions });

  const effectiveSession = sessionId || sessions.data?.[0]?.id || "";

  const summary = useQuery({
    queryKey: ["att-summary", effectiveSession, date],
    queryFn: () => attendanceSummary(effectiveSession, date),
    enabled: Boolean(effectiveSession),
  });

  const logs = useQuery({
    queryKey: ["att-logs", effectiveSession, date],
    queryFn: () =>
      listAttendanceLogs({ session_id: effectiveSession, date, limit: 200, offset: 0 }),
    enabled: Boolean(effectiveSession),
  });

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["att-summary"] });
    qc.invalidateQueries({ queryKey: ["att-logs"] });
  };

  const process = useMutation({
    mutationFn: processEvents,
    onSuccess: (r) => {
      setMsg(`Processed ${r.processed} events · ${r.logs_created} logs created · ${r.unmatched} unmatched`);
      refresh();
    },
    onError: (e) => setMsg(errorMessage(e)),
  });

  const runSweep = useMutation({
    mutationFn: () => sweep(effectiveSession, date),
    onSuccess: (r) => {
      setMsg(r.skipped_reason ? `Sweep skipped: ${r.skipped_reason}` : `Marked ${r.marked_absent} absent`);
      refresh();
    },
    onError: (e) => setMsg(errorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="page-title">Attendance</h1>
          <p className="page-subtitle">Review daily attendance, process scans, and run sweeps.</p>
        </div>
        <button className="btn-ghost" onClick={() => setShowCreate((v) => !v)}>
          <Plus className="h-4 w-4" />
          {showCreate ? "Cancel" : "New session"}
        </button>
      </div>

      {showCreate && <CreateSession onDone={() => setShowCreate(false)} />}

      <div className="card flex flex-wrap items-end gap-4 p-4">
        <div>
          <label className="label">Session</label>
          <select
            className="input"
            value={effectiveSession}
            onChange={(e) => setSessionId(e.target.value)}
          >
            {sessions.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.start_time.slice(0, 5)}–{s.end_time.slice(0, 5)})
              </option>
            ))}
            {sessions.data?.length === 0 && <option value="">No sessions yet</option>}
          </select>
        </div>
        <div>
          <label className="label">Date</label>
          <input
            type="date"
            className="input"
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
        </div>
        <button className="btn-ghost" disabled={process.isPending} onClick={() => process.mutate()}>
          <Zap className="h-4 w-4" />
          Process events
        </button>
        <button
          className="btn-ghost"
          disabled={runSweep.isPending || !effectiveSession}
          onClick={() => runSweep.mutate()}
        >
          <RefreshCw className="h-4 w-4" />
          Run sweep
        </button>
      </div>

      {msg && (
        <div className="rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-700 ring-1 ring-inset ring-brand-100">
          {msg}
        </div>
      )}

      {effectiveSession && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
            {(["present", "late", "absent", "excused", "total"] as const).map((k) => (
              <div key={k} className="card p-4">
                <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{k}</div>
                <div className={`mt-1 text-3xl font-bold tracking-tight ${SUMMARY_ACCENTS[k]}`}>
                  {summary.data ? summary.data[k] : "—"}
                </div>
              </div>
            ))}
          </div>

          <ManualOverride sessionId={effectiveSession} date={date} onDone={refresh} />

          <div className="card overflow-hidden">
            <table className="table">
              <thead>
                <tr>
                  <th>Student</th>
                  <th>Status</th>
                  <th>Check time</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {logs.isLoading && (
                  <tr>
                    <td colSpan={4} className="px-4 py-6 text-center text-slate-400">
                      Loading…
                    </td>
                  </tr>
                )}
                {logs.data?.items.map((l) => (
                  <tr key={l.id}>
                    <td className="font-mono text-xs text-slate-600">{l.student_id.slice(0, 8)}</td>
                    <td>
                      <span className={`badge ${STATUS_STYLES[l.status]}`}>{l.status}</span>
                    </td>
                    <td className="text-slate-500">
                      {l.check_time ? new Date(l.check_time).toLocaleTimeString() : "—"}
                    </td>
                    <td className="text-slate-500">{l.source}</td>
                  </tr>
                ))}
                {logs.data && logs.data.items.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-4 py-10 text-center text-slate-400">
                      <CalendarCheck className="mx-auto mb-2 h-8 w-8 text-slate-300" />
                      No records for this session/date.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

function CreateSession({ onDone }: { onDone: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [start, setStart] = useState("07:00");
  const [end, setEnd] = useState("08:00");
  const [lateAfter, setLateAfter] = useState("07:30");
  const [weekdays, setWeekdays] = useState<number[]>([0, 1, 2, 3, 4]);
  const [error, setError] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: () =>
      createSession({
        name,
        session_type: "reporting",
        start_time: `${start}:00`,
        end_time: `${end}:00`,
        late_after: `${lateAfter}:00`,
        direction: "in",
        active_weekdays: weekdays,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["sessions"] });
      onDone();
    },
    onError: (e) => setError(errorMessage(e)),
  });

  const toggle = (d: number) =>
    setWeekdays((w) => (w.includes(d) ? w.filter((x) => x !== d) : [...w, d].sort()));

  return (
    <form
      className="card flex flex-wrap items-end gap-4 p-5"
      onSubmit={(e) => {
        e.preventDefault();
        create.mutate();
      }}
    >
      <div>
        <label className="label">Name</label>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} required />
      </div>
      <div>
        <label className="label">Start</label>
        <input type="time" className="input" value={start} onChange={(e) => setStart(e.target.value)} />
      </div>
      <div>
        <label className="label">Late after</label>
        <input
          type="time"
          className="input"
          value={lateAfter}
          onChange={(e) => setLateAfter(e.target.value)}
        />
      </div>
      <div>
        <label className="label">End</label>
        <input type="time" className="input" value={end} onChange={(e) => setEnd(e.target.value)} />
      </div>
      <div>
        <label className="label">Days</label>
        <div className="flex gap-1">
          {WEEKDAYS.map((d, i) => (
            <button
              type="button"
              key={d}
              onClick={() => toggle(i)}
              className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors ${
                weekdays.includes(i)
                  ? "bg-brand-600 text-white shadow-soft"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {d}
            </button>
          ))}
        </div>
      </div>
      <button className="btn-primary" disabled={create.isPending || !name}>
        Create session
      </button>
      {error && <p className="w-full text-sm text-red-600">{error}</p>}
    </form>
  );
}

function ManualOverride({
  sessionId,
  date,
  onDone,
}: {
  sessionId: string;
  date: string;
  onDone: () => void;
}) {
  const [studentId, setStudentId] = useState("");
  const [status, setStatus] = useState<AttendanceStatus>("excused");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const students = useQuery({
    queryKey: ["students", { limit: 100, offset: 0 }],
    queryFn: () => listStudents({ limit: 100, offset: 0 }),
  });

  const save = useMutation({
    mutationFn: () =>
      manualAttendance({ student_id: studentId, session_id: sessionId, date, status, note }),
    onSuccess: () => {
      setMsg("Saved");
      onDone();
    },
    onError: (e) => setMsg(errorMessage(e)),
  });

  return (
    <form
      className="card flex flex-wrap items-end gap-3 p-4"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <div className="text-sm font-medium text-slate-600">Manual override:</div>
      <select className="input w-56" value={studentId} onChange={(e) => setStudentId(e.target.value)} required>
        <option value="">Select student…</option>
        {students.data?.items.map((s) => (
          <option key={s.id} value={s.id}>
            {s.admission_number} — {s.full_name}
          </option>
        ))}
      </select>
      <select
        className="input w-36"
        value={status}
        onChange={(e) => setStatus(e.target.value as AttendanceStatus)}
      >
        <option value="present">Present</option>
        <option value="late">Late</option>
        <option value="absent">Absent</option>
        <option value="excused">Excused</option>
      </select>
      <input
        className="input w-48"
        placeholder="Note (optional)"
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <button className="btn-primary" disabled={save.isPending || !studentId}>
        Save
      </button>
      {msg && <span className="text-sm text-slate-500">{msg}</span>}
    </form>
  );
}
