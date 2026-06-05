"""Import all models so SQLAlchemy's metadata and Alembic see them."""

from app.models.academics import SchoolClass, Stream
from app.models.attendance import (
    AttendanceLog,
    AttendanceSession,
    AttendanceSource,
    AttendanceStatus,
    SessionType,
)
from app.models.audit import AuditLog
from app.models.calendar import Holiday
from app.models.consent import Consent, ConsentStatus
from app.models.device import Device, DeviceStatus
from app.models.device_event import DeviceEvent, ScanDirection
from app.models.guardian import Guardian, NotifyMethod, StudentGuardian
from app.models.location import Location, LocationKind
from app.models.notification import (
    Notification,
    NotificationChannel,
    NotificationStatus,
    NotificationTrigger,
    SmsBatch,
)
from app.models.password_reset import PasswordResetToken
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.plan import Plan
from app.models.rbac import Permission, Role, role_permissions
from app.models.report import Report, ReportFormat, ReportStatus, ReportType
from app.models.school import School, SchoolStatus
from app.models.session import Session
from app.models.student import Gender, Student, StudentStatus
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.user import SUPER_ADMIN_SLUG, User

__all__ = [
    "SchoolClass",
    "Stream",
    "AuditLog",
    "AttendanceLog",
    "AttendanceSession",
    "AttendanceSource",
    "AttendanceStatus",
    "SessionType",
    "Holiday",
    "Consent",
    "ConsentStatus",
    "Device",
    "DeviceStatus",
    "DeviceEvent",
    "ScanDirection",
    "Location",
    "LocationKind",
    "Guardian",
    "NotifyMethod",
    "StudentGuardian",
    "Notification",
    "NotificationChannel",
    "NotificationStatus",
    "NotificationTrigger",
    "SmsBatch",
    "PasswordResetToken",
    "Payment",
    "PaymentMethod",
    "PaymentStatus",
    "Plan",
    "Subscription",
    "SubscriptionStatus",
    "Permission",
    "Role",
    "role_permissions",
    "Report",
    "ReportFormat",
    "ReportStatus",
    "ReportType",
    "School",
    "SchoolStatus",
    "Session",
    "Gender",
    "Student",
    "StudentStatus",
    "User",
    "SUPER_ADMIN_SLUG",
]
