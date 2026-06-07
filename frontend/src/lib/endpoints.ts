import { api } from "@/lib/api";
import { useAuth } from "@/stores/auth";
import type {
  ActiveUser,
  ActiveUserSummary,
  AttendanceLog,
  AuditLog,
  AttendanceSession,
  AttendanceStatus,
  AttendanceSummary,
  Device,
  DeviceWithKey,
  Guardian,
  Location,
  LocationKind,
  Notification,
  NotificationStatus,
  Page,
  PasswordResetResult,
  Payment,
  Permission,
  Plan,
  Report,
  Role,
  ReportFormat,
  ReportType,
  School,
  SchoolLevel,
  Student,
  UserSearchResult,
  StudentGuardian,
  StudentStatus,
  Subscription,
  User,
} from "@/types";

// ---------------------------------------------------------------- auth
export interface LoginParams {
  email: string;
  password: string;
  totp_code?: string;
  subdomain: string;
}

export async function login(params: LoginParams): Promise<User> {
  // Set the tenant first so the request carries X-Tenant-Subdomain.
  useAuth.getState().setSubdomain(params.subdomain.trim());
  const { data } = await api.post("/auth/login", {
    email: params.email,
    password: params.password,
    totp_code: params.totp_code || undefined,
  });
  useAuth.getState().setTokens(data.access_token, data.refresh_token, data.id_token ?? "");
  const me = await api.get<User>("/auth/me");
  useAuth.getState().setUser(me.data);
  return me.data;
}

export async function changePassword(payload: {
  current_password: string;
  new_password: string;
}): Promise<User> {
  const { data } = await api.post<User>("/auth/change-password", payload);
  useAuth.getState().setUser(data); // clears must_change_password locally
  return data;
}

/** Public: request a reset link. Tenant scoped by subdomain; always succeeds. */
export async function forgotPassword(params: {
  email: string;
  subdomain: string;
}): Promise<void> {
  await api.post(
    "/auth/forgot-password",
    { email: params.email },
    params.subdomain ? { headers: { "X-Tenant-Subdomain": params.subdomain } } : undefined,
  );
}

/** Public: complete a reset using the emailed token. */
export async function resetPassword(payload: {
  token: string;
  new_password: string;
}): Promise<void> {
  await api.post("/auth/reset-password", payload);
}

export async function logout(): Promise<void> {
  const { refreshToken } = useAuth.getState();
  try {
    if (refreshToken) await api.post("/auth/logout", { refresh_token: refreshToken });
  } finally {
    useAuth.getState().logout();
  }
}

// ---------------------------------------------------------------- students
export interface StudentQuery {
  limit: number;
  offset: number;
  search?: string;
  status?: StudentStatus;
}

export async function listStudents(q: StudentQuery): Promise<Page<Student>> {
  const { data } = await api.get<Page<Student>>("/students", {
    params: {
      limit: q.limit,
      offset: q.offset,
      search: q.search || undefined,
      status: q.status || undefined,
    },
  });
  return data;
}

export interface StudentCreate {
  admission_number: string;
  full_name: string;
  gender?: "male" | "female" | "other";
  nemis_number?: string;
}

export async function createStudent(payload: StudentCreate): Promise<Student> {
  const { data } = await api.post<Student>("/students", payload);
  return data;
}

export async function getStudent(id: string): Promise<Student> {
  const { data } = await api.get<Student>(`/students/${id}`);
  return data;
}

// ---- student <-> guardian links
export async function listStudentGuardians(studentId: string): Promise<StudentGuardian[]> {
  const { data } = await api.get<StudentGuardian[]>(`/students/${studentId}/guardians`);
  return data;
}

export async function linkGuardian(
  studentId: string,
  payload: { guardian_id: string; is_primary: boolean; priority: number },
): Promise<StudentGuardian> {
  const { data } = await api.post<StudentGuardian>(`/students/${studentId}/guardians`, payload);
  return data;
}

export async function updateGuardianLink(
  studentId: string,
  guardianId: string,
  payload: {
    is_primary?: boolean;
    priority?: number;
    notify_enabled?: boolean;
    notify_until?: string | null;
  },
): Promise<StudentGuardian> {
  const { data } = await api.patch<StudentGuardian>(
    `/students/${studentId}/guardians/${guardianId}`,
    payload,
  );
  return data;
}

export async function unlinkGuardian(studentId: string, guardianId: string): Promise<void> {
  await api.delete(`/students/${studentId}/guardians/${guardianId}`);
}

export interface GuardianNotifyPayment {
  payment_id: string;
  status: string;
  amount_kes: number;
  phone: string;
  checkout_request_id: string | null;
  failure_reason: string | null;
}

/** Send the parent an M-Pesa STK push to enable an extra guardian's alerts. */
export async function requestGuardianNotifyPayment(
  studentId: string,
  guardianId: string,
): Promise<GuardianNotifyPayment> {
  const { data } = await api.post<GuardianNotifyPayment>(
    `/students/${studentId}/guardians/${guardianId}/request-notify-payment`,
  );
  return data;
}

// ---------------------------------------------------------------- school levels (platform / super admin manages; all authenticated users read)
export async function listSchoolLevels(): Promise<SchoolLevel[]> {
  const { data } = await api.get<SchoolLevel[]>("/school-levels");
  return data;
}

export async function createSchoolLevel(payload: {
  name: string;
  description?: string | null;
}): Promise<SchoolLevel> {
  const { data } = await api.post<SchoolLevel>("/school-levels", payload);
  return data;
}

export async function updateSchoolLevel(
  id: string,
  payload: { name?: string; description?: string | null; is_active?: boolean },
): Promise<SchoolLevel> {
  const { data } = await api.patch<SchoolLevel>(`/school-levels/${id}`, payload);
  return data;
}

export async function deleteSchoolLevel(id: string): Promise<void> {
  await api.delete(`/school-levels/${id}`);
}

// ---------------------------------------------------------------- schools (platform / super admin)
export async function listSchools(): Promise<School[]> {
  const { data } = await api.get<School[]>("/schools");
  return data;
}

export async function createSchool(payload: {
  name: string;
  subdomain: string;
  timezone?: string;
}): Promise<School> {
  const { data } = await api.post<School>("/schools", payload);
  return data;
}

/**
 * Create a school's first admin user. Runs against the target school's tenant
 * context by overriding the subdomain header for this one request (a super
 * admin's own stored subdomain is blank / platform).
 */
export async function createSchoolAdmin(
  subdomain: string,
  payload: { email: string; password: string; full_name?: string; role_slug: string },
): Promise<User> {
  const { data } = await api.post<User>("/users", payload, {
    headers: { "X-Tenant-Subdomain": subdomain },
  });
  return data;
}

/** List a school's users by acting within its tenant context (subdomain header). */
export async function listSchoolUsers(subdomain: string): Promise<User[]> {
  const { data } = await api.get<User[]>("/users", {
    headers: { "X-Tenant-Subdomain": subdomain },
  });
  return data;
}

/** Admin action: activate/deactivate and/or change a school user's role. */
export async function updateSchoolUser(
  subdomain: string,
  userId: string,
  payload: { is_active?: boolean; role_slug?: string },
): Promise<User> {
  const { data } = await api.patch<User>(`/users/${userId}`, payload, {
    headers: { "X-Tenant-Subdomain": subdomain },
  });
  return data;
}

/** Admin action: issue a new temporary password for a school user (shown once). */
export async function resetUserPassword(
  subdomain: string,
  userId: string,
): Promise<PasswordResetResult> {
  const { data } = await api.post<PasswordResetResult>(
    `/users/${userId}/reset-password`,
    {},
    { headers: { "X-Tenant-Subdomain": subdomain } },
  );
  return data;
}

/** Platform-wide user lookup (super admin): find a user and their school. */
export async function searchSchoolUsers(params: {
  q?: string;
  role?: string;
  is_active?: boolean;
}): Promise<UserSearchResult[]> {
  const { data } = await api.get<UserSearchResult[]>("/schools/user-search", {
    params: {
      q: params.q || undefined,
      role: params.role || undefined,
      is_active: params.is_active,
    },
  });
  return data;
}

// ---------------------------------------------------------------- roles (RBAC)
// All role/pool calls take an optional subdomain so a super admin can act within
// a specific school; a school admin omits it and uses their own tenant context.
const tenant = (subdomain?: string) =>
  subdomain ? { headers: { "X-Tenant-Subdomain": subdomain } } : undefined;

export async function listPermissions(subdomain?: string): Promise<Permission[]> {
  const { data } = await api.get<Permission[]>("/roles/permissions", tenant(subdomain));
  return data;
}

export async function listRoles(subdomain?: string): Promise<Role[]> {
  const { data } = await api.get<Role[]>("/roles", tenant(subdomain));
  return data;
}

export async function createRole(
  payload: { name: string; permissions: string[] },
  subdomain?: string,
): Promise<Role> {
  const { data } = await api.post<Role>("/roles", payload, tenant(subdomain));
  return data;
}

export async function updateRole(
  roleId: string,
  payload: { name?: string; permissions?: string[] },
  subdomain?: string,
): Promise<Role> {
  const { data } = await api.patch<Role>(`/roles/${roleId}`, payload, tenant(subdomain));
  return data;
}

export async function deleteRole(roleId: string, subdomain?: string): Promise<void> {
  await api.delete(`/roles/${roleId}`, tenant(subdomain));
}

// Global role templates (platform / super admin) — the baseline new schools start from.
export async function listRoleTemplates(): Promise<Role[]> {
  const { data } = await api.get<Role[]>("/role-templates");
  return data;
}

export async function listTemplatePermissions(): Promise<Permission[]> {
  const { data } = await api.get<Permission[]>("/role-templates/permissions");
  return data;
}

export async function updateRoleTemplate(roleId: string, permissions: string[]): Promise<Role> {
  const { data } = await api.patch<Role>(`/role-templates/${roleId}`, { permissions });
  return data;
}

export interface AllowedPermissions {
  restricted: boolean;
  allowed: string[];
}

export async function getAllowedPermissions(subdomain?: string): Promise<AllowedPermissions> {
  const { data } = await api.get<AllowedPermissions>("/roles/allowed-permissions", tenant(subdomain));
  return data;
}

export async function setAllowedPermissions(
  payload: AllowedPermissions,
  subdomain?: string,
): Promise<AllowedPermissions> {
  const { data } = await api.put<AllowedPermissions>(
    "/roles/allowed-permissions",
    payload,
    tenant(subdomain),
  );
  return data;
}

// ---------------------------------------------------------------- active users (platform)
export async function activeUsersSummary(): Promise<ActiveUserSummary> {
  const { data } = await api.get<ActiveUserSummary>("/active-users/summary");
  return data;
}

export async function listActiveUsers(params: {
  q?: string;
  role?: string;
  school_id?: string;
  signed_in?: boolean;
  online_only?: boolean;
  is_active?: boolean;
}): Promise<ActiveUser[]> {
  const { data } = await api.get<ActiveUser[]>("/active-users", {
    params: {
      q: params.q || undefined,
      role: params.role || undefined,
      school_id: params.school_id || undefined,
      signed_in: params.signed_in,
      online_only: params.online_only || undefined,
      is_active: params.is_active,
    },
  });
  return data;
}

/** Super admin: revoke (is_active=false) or restore a user's access, cross-school. */
export async function setUserAccess(
  userId: string,
  isActive: boolean,
): Promise<{ id: string; email: string; is_active: boolean }> {
  const { data } = await api.patch(`/active-users/${userId}`, { is_active: isActive });
  return data;
}

// ---------------------------------------------------------------- audit log (platform)
export async function listPlatformAuditLogs(params: {
  q?: string;
  action?: string;
  entity_type?: string;
  school_id?: string;
  limit: number;
  offset: number;
}): Promise<Page<AuditLog>> {
  const { data } = await api.get<Page<AuditLog>>("/audit-logs/platform", {
    params: {
      q: params.q || undefined,
      action: params.action || undefined,
      entity_type: params.entity_type || undefined,
      school_id: params.school_id || undefined,
      limit: params.limit,
      offset: params.offset,
    },
  });
  return data;
}

// ---------------------------------------------------------------- devices
export async function listDevices(): Promise<Device[]> {
  const { data } = await api.get<Device[]>("/devices");
  return data;
}

export async function registerDevice(payload: {
  serial_number: string;
  name?: string;
}): Promise<DeviceWithKey> {
  const { data } = await api.post<DeviceWithKey>("/devices", payload);
  return data;
}

export async function updateDevice(
  deviceId: string,
  payload: { name?: string; location_id?: string | null },
): Promise<Device> {
  const { data } = await api.patch<Device>(`/devices/${deviceId}`, payload);
  return data;
}

export async function listLocations(): Promise<Location[]> {
  const { data } = await api.get<Location[]>("/locations");
  return data;
}

export async function createLocation(payload: {
  name: string;
  kind: LocationKind;
}): Promise<Location> {
  const { data } = await api.post<Location>("/locations", payload);
  return data;
}

/** Revoke a device's API key (it can no longer reach the gateway). */
export async function revokeDevice(deviceId: string): Promise<Device> {
  const { data } = await api.post<Device>(`/devices/${deviceId}/revoke`);
  return data;
}

/** Issue a fresh API key for a device (the old one stops working); shown once. */
export async function rotateDeviceKey(deviceId: string): Promise<DeviceWithKey> {
  const { data } = await api.post<DeviceWithKey>(`/devices/${deviceId}/rotate-key`);
  return data;
}

// ---------------------------------------------------------------- attendance
export async function listSessions(): Promise<AttendanceSession[]> {
  const { data } = await api.get<AttendanceSession[]>("/attendance/sessions");
  return data;
}

export interface SessionCreate {
  name: string;
  session_type: "reporting" | "departure" | "custom";
  start_time: string;
  end_time: string;
  late_after?: string;
  direction?: "in" | "out";
  active_weekdays: number[];
}

export async function createSession(payload: SessionCreate): Promise<AttendanceSession> {
  const { data } = await api.post<AttendanceSession>("/attendance/sessions", payload);
  return data;
}

export async function listAttendanceLogs(params: {
  date?: string;
  session_id?: string;
  status?: AttendanceStatus;
  limit: number;
  offset: number;
}): Promise<Page<AttendanceLog>> {
  const { data } = await api.get<Page<AttendanceLog>>("/attendance/logs", { params });
  return data;
}

export async function attendanceSummary(
  session_id: string,
  date: string,
): Promise<AttendanceSummary> {
  const { data } = await api.get<AttendanceSummary>("/attendance/summary", {
    params: { session_id, date },
  });
  return data;
}

export async function processEvents(): Promise<{
  processed: number;
  logs_created: number;
  unmatched: number;
}> {
  const { data } = await api.post("/attendance/process");
  return data;
}

export async function sweep(
  session_id: string,
  date: string,
): Promise<{ marked_absent: number; skipped_reason: string | null }> {
  const { data } = await api.post("/attendance/sweep", { session_id, date });
  return data;
}

export async function manualAttendance(payload: {
  student_id: string;
  session_id: string;
  date: string;
  status: AttendanceStatus;
  note?: string;
}): Promise<AttendanceLog> {
  const { data } = await api.post<AttendanceLog>("/attendance/manual", payload);
  return data;
}

// ---------------------------------------------------------------- notifications
export async function listNotifications(params: {
  status?: NotificationStatus;
  limit: number;
  offset: number;
}): Promise<Page<Notification>> {
  const { data } = await api.get<Page<Notification>>("/notifications", { params });
  return data;
}

export async function dispatchNotifications(): Promise<{
  sent: number;
  failed: number;
  sms_batches: number;
}> {
  const { data } = await api.post("/notifications/dispatch");
  return data;
}

// ---------------------------------------------------------------- reports
export async function listReports(): Promise<Report[]> {
  const { data } = await api.get<Report[]>("/reports");
  return data;
}

export async function createReport(payload: {
  report_type: ReportType;
  fmt: ReportFormat;
  params: Record<string, string>;
}): Promise<Report> {
  const { data } = await api.post<Report>("/reports", payload);
  return data;
}

/** Download a report file as a Blob (auth headers applied by the interceptor). */
export async function downloadReport(id: string): Promise<{ blob: Blob; filename: string }> {
  const resp = await api.get(`/reports/${id}/download`, { responseType: "blob" });
  const disposition = resp.headers["content-disposition"] ?? "";
  const match = /filename="?([^"]+)"?/.exec(disposition);
  return { blob: resp.data as Blob, filename: match?.[1] ?? `report-${id}` };
}

// ---------------------------------------------------------------- guardians
export async function listGuardians(): Promise<Guardian[]> {
  const { data } = await api.get<Guardian[]>("/guardians");
  return data;
}

export async function createGuardian(payload: {
  name: string;
  phone: string;
  email?: string;
  relationship?: string;
  preferred_method: "sms" | "email" | "both";
}): Promise<Guardian> {
  const { data } = await api.post<Guardian>("/guardians", payload);
  return data;
}

// ---------------------------------------------------------------- billing
export async function listPlans(): Promise<Plan[]> {
  const { data } = await api.get<Plan[]>("/plans");
  return data;
}

export async function listSubscriptions(): Promise<Subscription[]> {
  const { data } = await api.get<Subscription[]>("/subscriptions");
  return data;
}

export async function currentSubscription(): Promise<Subscription | null> {
  const { data } = await api.get<Subscription | null>("/subscriptions/current");
  return data;
}

export async function subscribe(
  plan_id: string,
  phone: string,
): Promise<{ subscription: Subscription; payment: Payment }> {
  const { data } = await api.post("/subscriptions", { plan_id, phone });
  return data;
}

export async function listPayments(): Promise<Payment[]> {
  const { data } = await api.get<Payment[]>("/payments");
  return data;
}
