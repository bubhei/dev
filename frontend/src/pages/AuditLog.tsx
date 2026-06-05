import { useQuery } from "@tanstack/react-query";
import { Building2, ScrollText, Search, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";

import { listPlatformAuditLogs, listSchools } from "@/lib/endpoints";
import { useAuth } from "@/stores/auth";
import type { AuditLog as AuditLogRow } from "@/types";

const PAGE_SIZE = 50;

function prettyAction(action: string): string {
  return action.replace(/[._]/g, " ");
}

// Light colour-coding by the action's domain/verb.
function actionStyle(action: string): string {
  if (/revok|delete|disable|fail/.test(action)) return "bg-red-50 text-red-700 ring-red-100";
  if (/restore|create|register|login|activate/.test(action))
    return "bg-emerald-50 text-emerald-700 ring-emerald-100";
  if (/reset|update|change|rotate/.test(action)) return "bg-amber-50 text-amber-700 ring-amber-100";
  return "bg-slate-100 text-slate-600 ring-slate-200";
}

function detailSummary(details: Record<string, unknown>): string {
  const entries = Object.entries(details ?? {});
  if (entries.length === 0) return "";
  return entries.map(([k, v]) => `${k}=${typeof v === "object" ? JSON.stringify(v) : v}`).join(", ");
}

export default function AuditLog() {
  const user = useAuth((s) => s.user);
  const isSuperAdmin = user?.role === "super_admin";

  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [schoolId, setSchoolId] = useState("");
  const [page, setPage] = useState(0);
  useEffect(() => {
    const t = setTimeout(() => {
      setDebounced(query.trim());
      setPage(0);
    }, 300);
    return () => clearTimeout(t);
  }, [query]);

  const schools = useQuery({ queryKey: ["schools"], queryFn: listSchools, enabled: isSuperAdmin });

  const logs = useQuery({
    queryKey: ["audit-log", debounced, schoolId, page],
    queryFn: () =>
      listPlatformAuditLogs({
        q: debounced.length >= 2 ? debounced : undefined,
        school_id: schoolId || undefined,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
    enabled: isSuperAdmin,
  });

  if (!isSuperAdmin) {
    return (
      <div className="card flex items-center gap-3 p-6 text-sm text-slate-600">
        <ShieldAlert className="h-5 w-5 text-amber-500" />
        The platform audit log is available to super admins only.
      </div>
    );
  }

  const total = logs.data?.total ?? 0;
  const maxPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="page-title">Audit log</h1>
        <p className="page-subtitle">
          Immutable, platform-wide record of who did what, where, and when.
        </p>
      </div>

      <div className="card flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[16rem] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input pl-10"
            placeholder="Search by actor or action…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <select
          className="input w-auto"
          value={schoolId}
          onChange={(e) => {
            setSchoolId(e.target.value);
            setPage(0);
          }}
        >
          <option value="">All schools</option>
          {schools.data?.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </div>

      <div className="card overflow-hidden">
        <table className="table">
          <thead>
            <tr>
              <th>When</th>
              <th>Actor</th>
              <th>Action</th>
              <th>Target</th>
              <th>School</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {logs.isLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  Loading…
                </td>
              </tr>
            )}
            {logs.data?.items.map((row: AuditLogRow) => (
              <tr key={row.id}>
                <td className="whitespace-nowrap text-xs text-slate-500">
                  {new Date(row.created_at).toLocaleString()}
                </td>
                <td className="text-sm">
                  <div className="font-medium text-slate-800">{row.actor_label || "—"}</div>
                  {row.ip_address && (
                    <div className="font-mono text-[11px] text-slate-400">{row.ip_address}</div>
                  )}
                </td>
                <td>
                  <span className={`badge ${actionStyle(row.action)}`}>
                    {prettyAction(row.action)}
                  </span>
                </td>
                <td className="text-xs text-slate-500">
                  {row.entity_type ? (
                    <>
                      <span className="text-slate-600">{row.entity_type}</span>
                      {row.entity_id && (
                        <span className="font-mono"> · {row.entity_id.slice(0, 8)}</span>
                      )}
                    </>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {row.school ? (
                    <span className="inline-flex items-center gap-1.5 text-sm text-slate-700">
                      <Building2 className="h-3.5 w-3.5 text-slate-400" />
                      {row.school.name}
                    </span>
                  ) : (
                    <span className="badge bg-violet-50 text-violet-700 ring-violet-100">
                      Platform
                    </span>
                  )}
                </td>
                <td className="max-w-xs truncate font-mono text-[11px] text-slate-500">
                  {detailSummary(row.details) || "—"}
                </td>
              </tr>
            ))}
            {logs.data && logs.data.items.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                  <ScrollText className="mx-auto mb-2 h-8 w-8 text-slate-300" />
                  No audit entries match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-sm text-slate-500">
        <span>{total} entries</span>
        <div className="flex items-center gap-2">
          <button className="btn-ghost" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
            Prev
          </button>
          <span>
            Page {page + 1} / {maxPage + 1}
          </span>
          <button
            className="btn-ghost"
            disabled={page >= maxPage}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
