import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mail, Phone, Plus, UsersRound, X } from "lucide-react";
import { useState } from "react";

import { errorMessage } from "@/lib/api";
import { createGuardian, listGuardians } from "@/lib/endpoints";

const METHOD_STYLES: Record<string, string> = {
  sms: "bg-blue-50 text-blue-700 ring-blue-100",
  email: "bg-violet-50 text-violet-700 ring-violet-100",
  both: "bg-emerald-50 text-emerald-700 ring-emerald-100",
};

export default function Guardians() {
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [relationship, setRelationship] = useState("");
  const [method, setMethod] = useState<"sms" | "email" | "both">("sms");
  const [error, setError] = useState<string | null>(null);

  const guardians = useQuery({ queryKey: ["guardians"], queryFn: listGuardians });

  const create = useMutation({
    mutationFn: () =>
      createGuardian({
        name,
        phone,
        email: email || undefined,
        relationship: relationship || undefined,
        preferred_method: method,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["guardians"] });
      setName("");
      setPhone("");
      setEmail("");
      setRelationship("");
      setError(null);
      setShowForm(false);
    },
    onError: (e) => setError(errorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="page-title">Guardians</h1>
          <p className="page-subtitle">Parents and guardians who receive attendance alerts.</p>
        </div>
        <button className="btn-primary" onClick={() => setShowForm((v) => !v)}>
          {showForm ? <X className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
          {showForm ? "Cancel" : "Add guardian"}
        </button>
      </div>

      {showForm && (
        <form
          className="card animate-fade-in grid grid-cols-1 gap-4 p-5 sm:grid-cols-3"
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
            <label className="label">Phone</label>
            <input
              className="input"
              placeholder="07XXXXXXXX"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="label">Email</label>
            <input
              className="input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div>
            <label className="label">Relationship</label>
            <input
              className="input"
              placeholder="mother / father / guardian"
              value={relationship}
              onChange={(e) => setRelationship(e.target.value)}
            />
          </div>
          <div>
            <label className="label">Notify via</label>
            <select
              className="input"
              value={method}
              onChange={(e) => setMethod(e.target.value as "sms" | "email" | "both")}
            >
              <option value="sms">SMS</option>
              <option value="email">Email</option>
              <option value="both">Both</option>
            </select>
          </div>
          {error && (
            <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-100 sm:col-span-3">
              {error}
            </div>
          )}
          <div className="sm:col-span-3">
            <button className="btn-primary" disabled={create.isPending}>
              {create.isPending ? "Saving…" : "Save guardian"}
            </button>
          </div>
        </form>
      )}

      <div className="card overflow-hidden">
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Phone</th>
              <th>Email</th>
              <th>Relationship</th>
              <th>Notify</th>
            </tr>
          </thead>
          <tbody>
            {guardians.isLoading && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                  Loading…
                </td>
              </tr>
            )}
            {guardians.data?.map((g) => (
              <tr key={g.id}>
                <td className="font-medium text-slate-800">{g.name}</td>
                <td>
                  <span className="inline-flex items-center gap-1.5 font-mono text-xs text-slate-600">
                    <Phone className="h-3 w-3 text-slate-400" />
                    {g.phone}
                  </span>
                </td>
                <td className="text-slate-500">
                  {g.email ? (
                    <span className="inline-flex items-center gap-1.5">
                      <Mail className="h-3 w-3 text-slate-400" />
                      {g.email}
                    </span>
                  ) : (
                    "—"
                  )}
                </td>
                <td className="capitalize text-slate-500">{g.relationship || "—"}</td>
                <td>
                  <span
                    className={`badge uppercase ${METHOD_STYLES[g.preferred_method] ?? "bg-slate-100 text-slate-600 ring-slate-200"}`}
                  >
                    {g.preferred_method}
                  </span>
                </td>
              </tr>
            ))}
            {guardians.data && guardians.data.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                  <UsersRound className="mx-auto mb-2 h-8 w-8 text-slate-300" />
                  No guardians yet — add one to start sending alerts.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
