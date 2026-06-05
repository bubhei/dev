import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Send } from "lucide-react";
import { useState } from "react";

import { errorMessage } from "@/lib/api";
import { dispatchNotifications, listNotifications } from "@/lib/endpoints";
import type { NotificationStatus } from "@/types";

const PAGE_SIZE = 25;
const STATUS_STYLES: Record<NotificationStatus, string> = {
  pending: "bg-slate-100 text-slate-600 ring-slate-200",
  sent: "bg-blue-50 text-blue-700 ring-blue-100",
  delivered: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  failed: "bg-red-50 text-red-700 ring-red-100",
};

export default function Notifications() {
  const qc = useQueryClient();
  const [status, setStatus] = useState<NotificationStatus | "">("");
  const [page, setPage] = useState(0);
  const [msg, setMsg] = useState<string | null>(null);

  const query = useQuery({
    queryKey: ["notifications", status, page],
    queryFn: () =>
      listNotifications({
        status: status || undefined,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
  });

  const dispatch = useMutation({
    mutationFn: dispatchNotifications,
    onSuccess: (r) => {
      setMsg(`Dispatched: ${r.sent} sent, ${r.failed} failed, ${r.sms_batches} SMS batch(es)`);
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
    onError: (e) => setMsg(errorMessage(e)),
  });

  const total = query.data?.total ?? 0;
  const maxPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="page-title">Notifications</h1>
          <p className="page-subtitle">Attendance alerts queued and sent to guardians.</p>
        </div>
        <button
          className="btn-primary"
          disabled={dispatch.isPending}
          onClick={() => dispatch.mutate()}
        >
          <Send className="h-4 w-4" />
          {dispatch.isPending ? "Dispatching…" : "Dispatch pending"}
        </button>
      </div>

      {msg && (
        <div className="rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-700 ring-1 ring-inset ring-brand-100">
          {msg}
        </div>
      )}

      <select
        className="input max-w-xs"
        value={status}
        onChange={(e) => {
          setStatus(e.target.value as NotificationStatus | "");
          setPage(0);
        }}
      >
        <option value="">All statuses</option>
        <option value="pending">Pending</option>
        <option value="sent">Sent</option>
        <option value="delivered">Delivered</option>
        <option value="failed">Failed</option>
      </select>

      <div className="card overflow-hidden">
        <table className="table">
          <thead>
            <tr>
              <th>Trigger</th>
              <th>Channel</th>
              <th>Recipient</th>
              <th>Message</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {query.isLoading && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                  Loading…
                </td>
              </tr>
            )}
            {query.data?.items.map((n) => (
              <tr key={n.id}>
                <td className="capitalize text-slate-700">{n.trigger.replace("_", " ")}</td>
                <td className="uppercase text-slate-500">{n.channel}</td>
                <td className="font-mono text-xs text-slate-600">{n.recipient}</td>
                <td className="max-w-md truncate text-slate-600">{n.message}</td>
                <td>
                  <span className={`badge ${STATUS_STYLES[n.status]}`}>{n.status}</span>
                </td>
              </tr>
            ))}
            {query.data && query.data.items.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                  <Bell className="mx-auto mb-2 h-8 w-8 text-slate-300" />
                  No notifications {status ? `with status "${status}"` : "yet"}.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-sm text-slate-500">
        <span>{total} total</span>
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
