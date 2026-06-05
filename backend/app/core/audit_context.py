"""Per-request audit context: who is acting and from where.

Populated by the DB dependency (ip/user-agent) and the auth dependency
(actor), then read by ``app.services.audit.record`` so audited actions don't
have to thread actor/ip through every call.
"""

import uuid
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class AuditContext:
    actor_user_id: uuid.UUID | None = None
    actor_label: str = ""
    ip_address: str | None = None
    user_agent: str | None = None


_ctx: ContextVar[AuditContext | None] = ContextVar("audit_context", default=None)


def get_audit_context() -> AuditContext:
    return _ctx.get() or AuditContext()


def set_audit_context(ctx: AuditContext) -> None:
    _ctx.set(ctx)


def update_audit_actor(actor_user_id: uuid.UUID, actor_label: str) -> None:
    ctx = get_audit_context()
    ctx.actor_user_id = actor_user_id
    ctx.actor_label = actor_label
    _ctx.set(ctx)
