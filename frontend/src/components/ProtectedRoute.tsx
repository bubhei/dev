import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "@/stores/auth";

export default function ProtectedRoute() {
  const accessToken = useAuth((s) => s.accessToken);
  const user = useAuth((s) => s.user);
  const location = useLocation();

  if (!accessToken) return <Navigate to="/login" replace />;

  // A user with an admin-issued temporary password must rotate it before doing
  // anything else; trap them on the change-password screen until they do.
  if (user?.must_change_password && location.pathname !== "/change-password") {
    return <Navigate to="/change-password" replace />;
  }

  return <Outlet />;
}
