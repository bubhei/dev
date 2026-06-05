import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileBarChart } from "lucide-react";
import { useState } from "react";

import { errorMessage } from "@/lib/api";
import { createReport, downloadReport, listReports, listSessions } from "@/lib/endpoints";
import type { ReportFormat, ReportStatus, ReportType } from "@/types";

const NEEDS_SESSION: ReportType[] = ["daily_attendance", "absence", "late"];
const NEEDS_DATE: ReportType[] = ["daily_attendance", "absence", "late", "school_summary"];

const STATUS_STYLES: Record<ReportStatus, string> = {
  ready: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  pending: "bg-slate-100 text-slate-600 ring-slate-200",
  failed: "bg-red-50 text-red-700 ring-red-100",
};

const TYPE_LABELS: Record<ReportType, string> = {
  daily_attendance: "Daily attendance",
  absence: "Absence",
  late: "Late",
  school_summary: "School summary",
  device_activity: "Device activity",
};

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function Reports() {
  const qc = useQueryClient();
  const [type, setType] = useState<ReportType>("daily_attendance");
  const [fmt, setFmt] = useState<ReportFormat>("csv");
  const [date, setDate] = useState(todayIso());
  const [sessionId, setSessionId] = useState("");
  const [error, setError] = useState<string | null>(null);

  const sessions = useQuery({ queryKey: ["sessions"], queryFn: listSessions });
  const reports = useQuery({ queryKey: ["reports"], queryFn: listReports });

  const generate = useMutation({
    mutationFn: () => {
      const params: Record<string, string> = {};
      if (NEEDS_DATE.includes(type)) params.date = date;
      if (NEEDS_SESSION.includes(type)) params.session_id = sessionId;
      return createReport({ report_type: type, fmt, params });
    },
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["reports"] });
    },
    onError: (e) => setError(errorMessage(e)),
  });

  async function handleDownload(id: string) {
    const { blob, filename } = await downloadReport(id);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="page-title">Reports</h1>
        <p className="page-subtitle">Generate and download attendance reports.</p>
      </div>

      <form
        className="card flex flex-wrap items-end gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          generate.mutate();
        }}
      >
        <div>
          <label className="label">Type</label>
          <select
            className="input"
            value={type}
            onChange={(e) => setType(e.target.value as ReportType)}
          >
            <option value="daily_attendance">Daily attendance</option>
            <option value="absence">Absence</option>
            <option value="late">Late</option>
            <option value="school_summary">School summary</option>
            <option value="device_activity">Device activity</option>
          </select>
        </div>
        <div>
          <label className="label">Format</label>
          <select
            className="input"
            value={fmt}
            onChange={(e) => setFmt(e.target.value as ReportFormat)}
          >
            <option value="csv">CSV</option>
            <option value="xlsx">Excel</option>
            <option value="json">JSON</option>
          </select>
        </div>
        {NEEDS_DATE.includes(type) && (
          <div>
            <label className="label">Date</label>
            <input
              type="date"
              className="input"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
          </div>
        )}
        {NEEDS_SESSION.includes(type) && (
          <div>
            <label className="label">Session</label>
            <select
              className="input"
              value={sessionId}
              onChange={(e) => setSessionId(e.target.value)}
              required
            >
              <option value="">Select…</option>
              {sessions.data?.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
        )}
        <button className="btn-primary" disabled={generate.isPending}>
          <FileBarChart className="h-4 w-4" />
          {generate.isPending ? "Generating…" : "Generate"}
        </button>
        {error && <p className="w-full text-sm text-red-600">{error}</p>}
      </form>

      <div className="card overflow-hidden">
        <table className="table">
          <thead>
            <tr>
              <th>Type</th>
              <th>Format</th>
              <th>Rows</th>
              <th>Status</th>
              <th>Created</th>
              <th className="w-28" />
            </tr>
          </thead>
          <tbody>
            {reports.isLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  Loading…
                </td>
              </tr>
            )}
            {reports.data?.map((r) => (
              <tr key={r.id}>
                <td className="font-medium text-slate-800">
                  {TYPE_LABELS[r.report_type] ?? r.report_type}
                </td>
                <td className="uppercase text-slate-500">{r.fmt}</td>
                <td className="text-slate-600">{r.row_count}</td>
                <td>
                  <span className={`badge ${STATUS_STYLES[r.status]}`}>{r.status}</span>
                </td>
                <td className="text-slate-500">{new Date(r.created_at).toLocaleString()}</td>
                <td className="text-right">
                  {r.status === "ready" && (
                    <button className="btn-ghost px-2.5 py-1.5 text-xs" onClick={() => handleDownload(r.id)}>
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {reports.data && reports.data.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                  <FileBarChart className="mx-auto mb-2 h-8 w-8 text-slate-300" />
                  No reports yet — generate one above.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
