"""Location / gate model (tenant-scoped). Devices are assigned to a location."""

import enum

from sqlalchemy import Enum as SAEnum
from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import SoftDeleteMixin, TenantMixin, TimestampMixin, UUIDPKMixin


class LocationKind(enum.StrEnum):
    gate = "gate"
    building = "building"
    other = "other"


class Location(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, TenantMixin, Base):
    __tablename__ = "locations"
    __table_args__ = (UniqueConstraint("school_id", "name", name="uq_locations_school_name"),)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[LocationKind] = mapped_column(
        SAEnum(LocationKind, name="location_kind"), default=LocationKind.gate, nullable=False
    )
