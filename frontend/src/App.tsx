import { Route, Routes } from "react-router-dom";

import Layout from "@/components/Layout";
import ProtectedRoute from "@/components/ProtectedRoute";
import { SchoolUserOnly, SuperAdminOnly } from "@/components/RoleGuard";
import AccessControl from "@/pages/AccessControl";
import ActiveUsers from "@/pages/ActiveUsers";
import Attendance from "@/pages/Attendance";
import AuditLog from "@/pages/AuditLog";
import AuthCallback from "@/pages/AuthCallback";
import Billing from "@/pages/Billing";
import Dashboard from "@/pages/Dashboard";
import Devices from "@/pages/Devices";
import Guardians from "@/pages/Guardians";
import Login from "@/pages/Login";
import Notifications from "@/pages/Notifications";
import OnboardingWizard from "@/pages/OnboardingWizard";
import Reports from "@/pages/Reports";
import Roles from "@/pages/Roles";
import SchoolDetail from "@/pages/SchoolDetail";
import SchoolLevels from "@/pages/SchoolLevels";
import Schools from "@/pages/Schools";
import StudentDetail from "@/pages/StudentDetail";
import Students from "@/pages/Students";
import Users from "@/pages/Users";

export default function App() {
  return (
    <Routes>
      {/* Public */}
      <Route path="/login" element={<Login />} />
      <Route path="/callback" element={<AuthCallback />} />

      {/* Authenticated */}
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>

          {/* ── Super admin routes ── */}
          <Route element={<SuperAdminOnly />}>
            <Route index element={<Dashboard />} />
            <Route path="/schools" element={<Schools />} />
            <Route path="/schools/:id" element={<SchoolDetail />} />
            <Route path="/onboarding/new" element={<OnboardingWizard />} />
            <Route path="/school-levels" element={<SchoolLevels />} />
            <Route path="/active-users" element={<ActiveUsers />} />
            <Route path="/audit-log" element={<AuditLog />} />
          </Route>

          {/* ── School user routes ── */}
          <Route element={<SchoolUserOnly />}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/students" element={<Students />} />
            <Route path="/students/:id" element={<StudentDetail />} />
            <Route path="/guardians" element={<Guardians />} />
            <Route path="/devices" element={<Devices />} />
            <Route path="/attendance" element={<Attendance />} />
            <Route path="/notifications" element={<Notifications />} />
            <Route path="/users" element={<Users />} />
            <Route path="/roles" element={<Roles />} />
            <Route path="/access-control" element={<AccessControl />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/billing" element={<Billing />} />
          </Route>

        </Route>
      </Route>
    </Routes>
  );
}
