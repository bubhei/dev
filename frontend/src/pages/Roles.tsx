import { Shield } from "lucide-react";

import RolesManager from "@/components/RolesManager";
import { useAuth } from "@/stores/auth";

export default function Roles() {
  const user = useAuth((s) => s.user);

  if (user && !user.permissions?.includes("roles:read")) {
    return (
      <div className="card flex items-center gap-3 p-6 text-sm text-slate-600">
        <Shield className="h-5 w-5 text-amber-500" />
        You don't have permission to view roles.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="page-title">Roles &amp; permissions</h1>
        <p className="page-subtitle">
          Tailor your school's roles. You can assign permissions within the set the platform allows.
        </p>
      </div>
      {/* School admin manages their own school's roles (no subdomain override, no pool editor). */}
      <RolesManager />
    </div>
  );
}
