"""Biometric consent service (PRD §15.3).

Consent gates fingerprint enrollment (enforced in the enrollment slice). Status
changes are timestamped for auditability.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.consent import Consent, ConsentStatus
from app.schemas.consent import ConsentUpdate
from app.services import audit as audit_service
from app.services.student import get_student


async def get_consent(db: AsyncSession, student_id: uuid.UUID) -> Consent:
    await get_student(db, student_id)  # 404 if student missing / cross-tenant
    consent = await db.scalar(select(Consent).where(Consent.student_id == student_id))
    if consent is None:
        raise NotFoundError("Consent record not found")
    return consent


async def set_consent(
    db: AsyncSession, student_id: uuid.UUID, data: ConsentUpdate, *, school_id: uuid.UUID
) -> Consent:
    await get_student(db, student_id)
    consent = await db.scalar(select(Consent).where(Consent.student_id == student_id))
    if consent is None:
        consent = Consent(school_id=school_id, student_id=student_id)
        db.add(consent)
    consent.status = data.status
    consent.granted_by = data.granted_by
    consent.status_changed_at = datetime.now(UTC)
    await db.flush()
    await audit_service.record(
        db,
        "consent.update",
        entity_type="student",
        entity_id=student_id,
        details={"status": data.status.value},
    )
    return consent


def is_enrollment_allowed(consent: Consent | None) -> bool:
    """The biometric enrollment gate: only 'granted' consent permits enrollment."""
    return consent is not None and consent.status == ConsentStatus.granted
