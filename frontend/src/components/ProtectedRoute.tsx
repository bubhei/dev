import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "@/stores/auth";

export default function ProtectedRoute() {
  const accessToken = useAuth((s) => s.accessToken);
  const user = useAuth((s) => s.user);

  if (!accessToken || !user) return <Navigate to="/login" replace />;

  return <Outlet />;
}
