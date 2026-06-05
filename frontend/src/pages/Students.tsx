import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";

import { errorMessage } from "@/lib/api";
import { createStudent, listStudents } from "@/lib/endpoints";
import type { StudentStatus } from "@/types";

const PAGE_SIZE = 20;

const STATUS_STYLES: Record<StudentStatus, string> = {
  active: "bg-green-100 text-green-700",
  inactive: "bg-slate-100 text-slate-600",
  transferred: "bg-amber-100 text-amber-700",
  graduated: "bg-blue-100 text-blue-700",
};

const createSchema = z.object({
  admission_number: z.string().min(1, "Required"),
  full_name: z.string().min(1, "Required"),
  gender: z.enum(["male", "female", "other"]).optional(),
});
type CreateValues = z.infer<typeof createSchema>;

export default function Students() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [showForm, setShowForm] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const offset = page * PAGE_SIZE;
  const query = useQuery({
    queryKey: ["students", { limit: PAGE_SIZE, offset, search }],
    queryFn: () => listStudents({ limit: PAGE_SIZE, offset, search }),
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<CreateValues>({ resolver: zodResolver(createSchema) });

  const create = useMutation({
    mutationFn: createStudent,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["students"] });
      reset();
      setShowForm(false);
      setFormError(null);
    },
    onError: (err) => setFormError(errorMessage(err, "Could not create student")),
  });

  const total = query.data?.total ?? 0;
  const maxPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Students</h1>
        <button className="btn-primary" onClick={() => setShowForm((v) => !v)}>
          {showForm ? "Cancel" : "Add student"}
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleSubmit((v) => create.mutate(v))}
          className="card grid grid-cols-1 gap-4 p-5 sm:grid-cols-4"
        >
          <div>
            <label className="label">Admission #</label>
            <input className="input" {...register("admission_number")} />
            {errors.admission_number && (
              <p className="mt-1 text-xs text-red-600">{errors.admission_number.message}</p>
            )}
          </div>
          <div className="sm:col-span-2">
            <label className="label">Full name</label>
            <input className="input" {...register("full_name")} />
            {errors.full_name && (
              <p className="mt-1 text-xs text-red-600">{errors.full_name.message}</p>
            )}
          </div>
          <div>
            <label className="label">Gender</label>
            <select className="input" {...register("gender")}>
              <option value="">—</option>
              <option value="male">Male</option>
              <option value="female">Female</option>
              <option value="other">Other</option>
            </select>
          </div>
          {formError && (
            <div className="sm:col-span-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}
          <div className="sm:col-span-4">
            <button className="btn-primary" disabled={isSubmitting}>
              {isSubmitting ? "Saving…" : "Save student"}
            </button>
          </div>
        </form>
      )}

      <input
        className="input max-w-xs"
        placeholder="Search name or admission #"
        value={search}
        onChange={(e) => {
          setSearch(e.target.value);
          setPage(0);
        }}
      />

      <div className="card overflow-hidden">
        <table className="table">
          <thead>
            <tr>
              <th>Admission #</th>
              <th>Name</th>
              <th>Gender</th>
              <th>Status</th>
              <th className="w-10" />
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
            {query.isError && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-red-600">
                  {errorMessage(query.error, "Failed to load students")}
                </td>
              </tr>
            )}
            {query.data?.items.map((s) => (
              <tr
                key={s.id}
                onClick={() => navigate(`/students/${s.id}`)}
                className="group cursor-pointer"
              >
                <td className="font-mono text-xs">{s.admission_number}</td>
                <td className="font-medium text-slate-800">{s.full_name}</td>
                <td className="capitalize text-slate-500">{s.gender ?? "—"}</td>
                <td>
                  <span className={`badge ${STATUS_STYLES[s.status]}`}>{s.status}</span>
                </td>
                <td className="text-right">
                  <ChevronRight className="ml-auto h-4 w-4 text-slate-300 transition-colors group-hover:text-brand-500" />
                </td>
              </tr>
            ))}
            {query.data && query.data.items.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                  No students found
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-sm text-slate-500">
        <span>{total} total</span>
        <div className="flex items-center gap-2">
          <button
            className="btn-ghost"
            disabled={page === 0}
            onClick={() => setPage((p) => Math.max(0, p - 1))}
          >
            Prev
          </button>
          <span>
            Page {page + 1} / {maxPage + 1}
          </span>
          <button
            className="btn-ghost"
            disabled={page >= maxPage}
            onClick={() => setPage((p) => Math.min(maxPage, p + 1))}
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
