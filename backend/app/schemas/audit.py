"""Audit log schema."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.schemas.user import SchoolBrief


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    school_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    actor_label: str
    action: str
    entity_type: str | None
    entity_id: str | None
    ip_address: str | None
    details: dict[str, Any]
    created_at: datetime


class AuditLogPlatformOut(AuditLogOut):
    """Audit row with its school resolved, for the super-admin platform view."""

    school: SchoolBrief | None = None

    @classmethod
    def from_row(cls, log, school) -> "AuditLogPlatformOut":
        return cls(
            id=log.id,
            school_id=log.school_id,
            actor_user_id=log.actor_user_id,
            actor_label=log.actor_label,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            ip_address=log.ip_address,
            details=log.details,
            created_at=log.created_at,
            school=SchoolBrief(id=school.id, name=school.name, subdomain=school.subdomain)
            if school
            else None,
        )
