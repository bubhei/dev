import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CreditCard, Loader2, Smartphone } from "lucide-react";
import { useState } from "react";

import { errorMessage } from "@/lib/api";
import { currentSubscription, listPayments, listPlans, subscribe } from "@/lib/endpoints";
import type { Plan, PaymentStatus, SubscriptionStatus } from "@/types";

const SUB_STYLES: Record<SubscriptionStatus, string> = {
  active: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  pending: "bg-amber-50 text-amber-700 ring-amber-100",
  expired: "bg-slate-100 text-slate-600 ring-slate-200",
  suspended: "bg-red-50 text-red-700 ring-red-100",
  cancelled: "bg-slate-100 text-slate-600 ring-slate-200",
};
const PAY_STYLES: Record<PaymentStatus, string> = {
  completed: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  pending: "bg-amber-50 text-amber-700 ring-amber-100",
  failed: "bg-red-50 text-red-700 ring-red-100",
};

const kes = (n: number) => `KES ${n.toLocaleString()}`;

export default function Billing() {
  const qc = useQueryClient();
  const [selected, setSelected] = useState<Plan | null>(null);
  const [phone, setPhone] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const plans = useQuery({ queryKey: ["plans"], queryFn: listPlans });
  const current = useQuery({ queryKey: ["subscription-current"], queryFn: currentSubscription });
  const payments = useQuery({ queryKey: ["payments"], queryFn: listPayments });

  const pay = useMutation({
    mutationFn: () => subscribe(selected!.id, phone),
    onSuccess: () => {
      setMsg(
        "STK push sent — approve the prompt on the payer's phone. Status updates on confirmation.",
      );
      setSelected(null);
      setPhone("");
      qc.invalidateQueries({ queryKey: ["payments"] });
      qc.invalidateQueries({ queryKey: ["subscription-current"] });
    },
    onError: (e) => setMsg(errorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="page-title">Billing</h1>
        <p className="page-subtitle">Your subscription, plans, and M-Pesa payment history.</p>
      </div>

      {/* Current subscription */}
      <div className="card flex flex-wrap items-center justify-between gap-3 p-5">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600 ring-1 ring-inset ring-brand-100">
            <CreditCard className="h-5 w-5" />
          </span>
          <div>
            <div className="text-sm font-medium text-slate-500">Current subscription</div>
            {current.data ? (
              <div className="mt-0.5 text-sm text-slate-600">
                {current.data.start_date} → {current.data.end_date}
              </div>
            ) : (
              <div className="mt-0.5 text-sm text-slate-400">No active subscription</div>
            )}
          </div>
        </div>
        {current.data && (
          <span className={`badge ${SUB_STYLES[current.data.status]}`}>{current.data.status}</span>
        )}
      </div>

      {msg && (
        <div className="flex items-start gap-2 rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-700 ring-1 ring-inset ring-brand-100">
          <Smartphone className="mt-0.5 h-4 w-4 shrink-0" />
          {msg}
        </div>
      )}

      {/* Plans */}
      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">Plans</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {plans.data?.map((p) => (
            <div key={p.id} className="card-hover flex flex-col p-5">
              <div className="text-lg font-semibold text-slate-900">{p.name}</div>
              <div className="mt-1 text-3xl font-bold tracking-tight text-brand-700">
                {kes(p.price_kes)}
              </div>
              <div className="text-xs text-slate-400">/ {p.billing_period}</div>
              <ul className="mt-4 space-y-2 text-sm text-slate-600">
                {[
                  `${p.student_limit || "Unlimited"} students`,
                  `${p.device_limit || "Unlimited"} devices`,
                  `${p.sms_quota.toLocaleString()} SMS / year`,
                ].map((f) => (
                  <li key={f} className="flex items-center gap-2">
                    <Check className="h-4 w-4 text-emerald-500" />
                    {f}
                  </li>
                ))}
              </ul>
              <button className="btn-primary mt-5" onClick={() => setSelected(p)}>
                Subscribe
              </button>
            </div>
          ))}
          {plans.data?.length === 0 && <p className="text-sm text-slate-400">No plans available.</p>}
        </div>
      </div>

      {/* Subscribe modal */}
      {selected && (
        <div className="fixed inset-0 z-10 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm">
          <div className="card w-full max-w-sm animate-fade-in-up p-6">
            <h3 className="text-lg font-semibold text-slate-900">Subscribe to {selected.name}</h3>
            <p className="mt-1 text-sm text-slate-500">
              {kes(selected.price_kes)} — an M-Pesa STK push will be sent to the number below.
            </p>
            <form
              className="mt-4 space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                pay.mutate();
              }}
            >
              <div>
                <label className="label">M-Pesa phone</label>
                <div className="relative">
                  <Smartphone className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    className="input pl-10"
                    placeholder="07XXXXXXXX"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" className="btn-ghost" onClick={() => setSelected(null)}>
                  Cancel
                </button>
                <button className="btn-primary" disabled={pay.isPending}>
                  {pay.isPending ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Sending…
                    </>
                  ) : (
                    "Send STK push"
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Payments */}
      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
          Payments
        </h2>
        <div className="card overflow-hidden">
          <table className="table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Amount</th>
                <th>Phone</th>
                <th>Receipt</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {payments.isLoading && (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                    Loading…
                  </td>
                </tr>
              )}
              {payments.data?.map((p) => (
                <tr key={p.id}>
                  <td className="text-slate-500">{new Date(p.created_at).toLocaleString()}</td>
                  <td className="font-medium text-slate-800">{kes(p.amount_kes)}</td>
                  <td className="font-mono text-xs text-slate-600">{p.phone}</td>
                  <td className="font-mono text-xs text-slate-500">{p.mpesa_receipt ?? "—"}</td>
                  <td>
                    <span className={`badge ${PAY_STYLES[p.status]}`}>{p.status}</span>
                  </td>
                </tr>
              ))}
              {payments.data && payments.data.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                    <CreditCard className="mx-auto mb-2 h-8 w-8 text-slate-300" />
                    No payments yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
