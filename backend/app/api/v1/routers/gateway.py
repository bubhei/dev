"""Device-facing gateway: authenticated by device API key (not RBAC/JWT).

Devices POST heartbeats and buffered scan batches here. Tenant scope is pinned
from the authenticated device, so no subdomain is required.
"""

from fastapi import APIRouter, Request

from app.api.deps import CurrentDevice, DbSession
from app.schemas.gateway import EventBatch, EventBatchResult, HeartbeatRequest, HeartbeatResponse
from app.services import gateway as gateway_service

router = APIRouter(prefix="/gateway", tags=["gateway"])


@router.post("/heartbeat", response_model=HeartbeatResponse)
async def heartbeat(
    body: HeartbeatRequest, request: Request, device: CurrentDevice, db: DbSession
) -> HeartbeatResponse:
    ip = request.client.host if request.client else None
    now = await gateway_service.record_heartbeat(
        db, device, firmware_version=body.firmware_version, ip=ip
    )
    return HeartbeatResponse(server_time=now)


@router.post("/events", response_model=EventBatchResult)
async def ingest_events(body: EventBatch, device: CurrentDevice, db: DbSession) -> EventBatchResult:
    return await gateway_service.ingest_events(db, device, body)
