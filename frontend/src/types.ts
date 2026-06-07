export interface User {
  id: string;
  email: string;
  full_name: string;
  school_id: string | null;
  role: string;
  permissions: string[];
  is_active: boolean;
}

export interface Branding {
  name: string;
  subdomain: string;
  logo_url: string | null;
  favicon_url: string | null;
  primary_color: string;
  secondary_color: string;
  tagline: string | null;
  support_email: string | null;
  keycloak_client_id: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

// ---------------------------------------------------------------- rbac
export interface Permission {
  code: string;
  description: string;
}

export interface Role {
  id: string;
  slug: string;
  name: string;
  is_system: boolean;
  school_id: string | null;
  permissions: string[];
}

// ---------------------------------------------------------------- school levels
export interface SchoolLevel {
  id: string;
  name: string;
  description: string | null;
  is_active: boolean;
}

// ---------------------------------------------------------------- schools (tenants/clients)
export type SchoolStatus = "active" | "inactive" | "suspended";
export type OnboardingStep =
  | "created"
  | "profile_complete"
  | "subscribed"
  | "devices_assigned"
  | "active";

export interface School {
  id: string;
  name: string;
  subdomain: string;
  status: SchoolStatus;
  timezone: string;
  logo_url: string | null;
  favicon_url: string | null;
  primary_color: string;
  secondary_color: string;
  tagline: string | null;
  support_email: string | null;
  support_phone: string | null;
  website: string | null;
  address: string | null;
  country: string;
  currency: string;
  onboarding_step: OnboardingStep;
  onboarded_at: string | null;
  keycloak_client_id: string | null;
  level_id: string | null;
  level: SchoolLevel | null;
}

export interface SchoolBrief {
  id: string;
  name: string;
  subdomain: string;
}

export interface UserSearchResult {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  school: SchoolBrief | null;
}

export interface ActiveUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  school: SchoolBrief | null;
  signed_in: boolean;
  session_count: number;
  online: boolean;
  last_seen_at: string | null;
  last_login: string | null;
}

export interface ActiveUserSummary {
  total_active: number;
  signed_in: number;
  online: number;
}

export interface AuditLog {
  id: string;
  school_id: string | null;
  actor_user_id: string | null;
  actor_label: string;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  ip_address: string | null;
  details: Record<string, unknown>;
  created_at: string;
  school: SchoolBrief | null;
}

export type StudentStatus = "active" | "inactive" | "transferred" | "graduated";

export interface Student {
  id: string;
  admission_number: string;
  full_name: string;
  gender: "male" | "female" | "other" | null;
  nemis_number: string | null;
  status: StudentStatus;
  photo_url: string | null;
  class_id: string | null;
  stream_id: string | null;
}

export interface Device {
  id: string;
  serial_number: string;
  name: string;
  firmware_version: string;
  ip_address: string | null;
  location_id: string | null;
  status: "active" | "revoked";
  online: boolean;
}

export type LocationKind = "gate" | "building" | "other";

export interface Location {
  id: string;
  name: string;
  kind: LocationKind;
}

export interface DeviceWithKey extends Device {
  api_key: string;
}

// ---------------------------------------------------------------- attendance
export type SessionType = "reporting" | "departure" | "custom";
export type AttendanceStatus = "present" | "late" | "absent" | "excused";

export interface AttendanceSession {
  id: string;
  name: string;
  session_type: SessionType;
  start_time: string;
  end_time: string;
  late_after: string | null;
  direction: "in" | "out" | null;
  active_weekdays: number[];
  is_active: boolean;
}

export interface AttendanceLog {
  id: string;
  student_id: string;
  session_id: string;
  date: string;
  status: AttendanceStatus;
  check_time: string | null;
  source: string;
  note: string;
}

export interface AttendanceSummary {
  session_id: string;
  date: string;
  present: number;
  late: number;
  absent: number;
  excused: number;
  total: number;
}

// ---------------------------------------------------------------- notifications
export type NotificationStatus = "pending" | "sent" | "delivered" | "failed";

export interface Notification {
  id: string;
  student_id: string | null;
  guardian_id: string | null;
  channel: "sms" | "email";
  trigger: "arrival" | "departure" | "late_arrival" | "absence";
  recipient: string;
  message: string;
  status: NotificationStatus;
  attempts: number;
  provider_message_id: string | null;
  created_at: string;
}

// ---------------------------------------------------------------- reports
export type ReportType =
  | "daily_attendance"
  | "absence"
  | "late"
  | "school_summary"
  | "device_activity";
export type ReportFormat = "csv" | "xlsx" | "json";
export type ReportStatus = "pending" | "ready" | "failed";

export interface Report {
  id: string;
  report_type: ReportType;
  fmt: ReportFormat;
  status: ReportStatus;
  params: Record<string, unknown>;
  filename: string | null;
  row_count: number;
  error: string | null;
  created_at: string;
}

// ---------------------------------------------------------------- guardians
export interface Guardian {
  id: string;
  name: string;
  phone: string;
  email: string | null;
  relationship: string;
  preferred_method: "sms" | "email" | "both";
}

export interface StudentGuardian {
  id: string;
  student_id: string;
  guardian_id: string;
  is_primary: boolean;
  priority: number;
  notify_enabled: boolean;
  notify_until: string | null;
}

// ---------------------------------------------------------------- billing
export interface Plan {
  id: string;
  code: string;
  name: string;
  price_kes: number;
  billing_period: string;
  student_limit: number;
  device_limit: number;
  sms_quota: number;
  features: Record<string, unknown>;
  is_active: boolean;
}

export type SubscriptionStatus = "pending" | "active" | "expired" | "suspended" | "cancelled";

export interface Subscription {
  id: string;
  plan_id: string;
  status: SubscriptionStatus;
  start_date: string | null;
  end_date: string | null;
}

export type PaymentStatus = "pending" | "completed" | "failed";

export interface Payment {
  id: string;
  subscription_id: string | null;
  amount_kes: number;
  phone: string;
  method: string;
  status: PaymentStatus;
  provider_ref: string | null;
  mpesa_receipt: string | null;
  failure_reason: string | null;
  created_at: string;
}

export interface PasswordResetResult {
  user_id: string;
  email: string;
  message: string;
}

export interface ApiError {
  detail: string | { code?: string; message?: string } | Array<{ msg: string }>;
}
