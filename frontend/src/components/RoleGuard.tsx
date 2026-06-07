/**
 * Role-based route guards.
 *
 * SuperAdminOnly  — renders children/outlet only for super_admin users;
 *                   school users are redirected to their dashboard.
 * SchoolUserOnly  — renders children/outlet only for school-scoped users;
 *                   super admin is redirected to the clients list.
 */

import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "@/stores/auth";

export function SuperAdminOnly() {
  const role = useAuth((s) => s.user?.role);
  if (role !== "super_admin") return <Navigate to="/" replace />;
  return <Outlet />;
}

export function SchoolUserOnly() {
  const role = useAuth((s) => s.user?.role);
  if (role === "super_admin") return <Navigate to="/schools" replace />;
  return <Outlet />;
}

/** Returns true when the current user has the given permission code. */
export function usePermission(code: string): boolean {
  const perms = useAuth((s) => s.user?.permissions ?? []);
  const role = useAuth((s) => s.user?.role);
  return role === "super_admin" || perms.includes(code);
}
