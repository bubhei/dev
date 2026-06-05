"""Device-facing gateway service: heartbeat + idempotent event ingestion.

Ingestion dedupes on (device_id, idempotency_key) so replayed/buffered batches
from an offline device never create duplicate rows (PRD §3.6). Events land
unprocessed; the attendance engine consumes them later.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device
from app.models.device_event import DeviceEvent
from app.schemas.gateway import EventBatch, EventBatchResult


async def record_heartbeat(
    db: AsyncSession, device: Device, *, firmware_version: str | None, ip: str | None
) -> datetime:
    now = datetime.now(UTC)
    device.last_heartbeat_at = now
    device.online = True
    if firmware_version:
        device.firmware_version = firmware_version
    if ip:
        device.ip_address = ip[:64]
    await db.flush()
    return now


async def ingest_events(db: AsyncSession, device: Device, batch: EventBatch) -> EventBatchResult:
    keys = [e.idempotency_key for e in batch.events]
    existing = set(
        (
            await db.scalars(
                select(DeviceEvent.idempotency_key).where(
                    DeviceEvent.device_id == device.id,
                    DeviceEvent.idempotency_key.in_(keys),
                )
            )
        ).all()
    )

    now = datetime.now(UTC)
    accepted = 0
    duplicates = 0
    seen_in_batch: set[str] = set()

    for event in batch.events:
        if event.idempotency_key in existing or event.idempotency_key in seen_in_batch:
            duplicates += 1
            continue
        db.add(
            DeviceEvent(
                school_id=device.school_id,
                device_id=device.id,
                idempotency_key=event.idempotency_key,
                external_user_id=event.external_user_id,
                direction=event.direction,
                device_timestamp=event.device_timestamp,
                received_at=now,
            )
        )
        seen_in_batch.add(event.idempotency_key)
        accepted += 1

    await db.flush()
    return EventBatchResult(accepted=accepted, duplicates=duplicates)
