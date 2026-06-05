import { Route, Routes } from "react-router-dom";

import Layout from "@/components/Layout";
import ProtectedRoute from "@/components/ProtectedRoute";
import AccessControl from "@/pages/AccessControl";
import ActiveUsers from "@/pages/ActiveUsers";
import Attendance from "@/pages/Attendance";
import AuditLog from "@/pages/AuditLog";
import Billing from "@/pages/Billing";
import ChangePassword from "@/pages/ChangePassword";
import Dashboard from "@/pages/Dashboard";
import Devices from "@/pages/Devices";
import ForgotPassword from "@/pages/ForgotPassword";
import Guardians from "@/pages/Guardians";
import Login from "@/pages/Login";
import ResetPassword from "@/pages/ResetPassword";
import Notifications from "@/pages/Notifications";
import Reports from "@/pages/Reports";
import Roles from "@/pages/Roles";
import SchoolDetail from "@/pages/SchoolDetail";
import Schools from "@/pages/Schools";
import StudentDetail from "@/pages/StudentDetail";
import Students from "@/pages/Students";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/change-password" element={<ChangePassword />} />
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="/schools" element={<Schools />} />
          <Route path="/schools/:id" element={<SchoolDetail />} />
          <Route path="/access-control" element={<AccessControl />} />
          <Route path="/active-users" element={<ActiveUsers />} />
          <Route path="/audit-log" element={<AuditLog />} />
          <Route path="/students" element={<Students />} />
          <Route path="/students/:id" element={<StudentDetail />} />
          <Route path="/guardians" element={<Guardians />} />
          <Route path="/devices" element={<Devices />} />
          <Route path="/attendance" element={<Attendance />} />
          <Route path="/notifications" element={<Notifications />} />
          <Route path="/roles" element={<Roles />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/billing" element={<Billing />} />
        </Route>
      </Route>
    </Routes>
  );
}
