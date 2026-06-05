import { useQuery } from "@tanstack/react-query";
import { Building2, ShieldAlert } from "lucide-react";
import { useState } from "react";

import RolesManager from "@/components/RolesManager";
import RoleTemplatesEditor from "@/components/RoleTemplatesEditor";
import { listSchools } from "@/lib/endpoints";
import { useAuth } from "@/stores/auth";

export default function AccessControl() {
  const user = useAuth((s) => s.user);
  const isSuperAdmin = user?.role === "super_admin";
  const [subdomain, setSubdomain] = useState("");

  const schools = useQuery({
    queryKey: ["schools"],
    queryFn: listSchools,
    enabled: isSuperAdmin,
  });

  if (!isSuperAdmin) {
    return (
      <div className="card flex items-center gap-3 p-6 text-sm text-slate-600">
        <ShieldAlert className="h-5 w-5 text-amber-500" />
        Access control is managed by platform super admins only.
      </div>
    );
  }

  const selected = schools.data?.find((s) => s.subdomain === subdomain);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="page-title">Access control</h1>
        <p className="page-subtitle">
          Manage the default role templates and each school's roles &amp; permission limits.
        </p>
      </div>

      {/* Platform-wide baseline */}
      <RoleTemplatesEditor />

      {/* Per-school roles + allowed-permission pool */}
      <div className="card p-5">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="label flex items-center gap-2">
              <Building2 className="h-4 w-4 text-brand-600" />
              Manage a school's roles &amp; permissions
            </label>
            <select
              className="input sm:w-72"
              value={subdomain}
              onChange={(e) => setSubdomain(e.target.value)}
            >
              <option value="">Select a school…</option>
              {schools.data?.map((s) => (
                <option key={s.id} value={s.subdomain}>
                  {s.name} ({s.subdomain})
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {selected && (
        <RolesManager key={selected.subdomain} subdomain={selected.subdomain} canManagePool />
      )}
    </div>
  );
}
