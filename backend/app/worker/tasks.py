"""Celery tasks — thin sync wrappers that run the async jobs.

Each task gets its own event loop via ``asyncio.run``; the jobs build a NullPool
engine internally, so there is no cross-loop connection reuse.
"""

import asyncio

from app.worker import jobs
from app.worker.celery_app import celery_app


@celery_app.task(name="jobs.process_events")
def process_events() -> int:
    return asyncio.run(jobs.process_all_events())


@celery_app.task(name="jobs.dispatch")
def dispatch() -> int:
    return asyncio.run(jobs.dispatch_all())


@celery_app.task(name="jobs.sweep_due")
def sweep_due() -> int:
    return asyncio.run(jobs.sweep_all_due())


@celery_app.task(name="jobs.expire_subscriptions")
def expire_subscriptions() -> int:
    return asyncio.run(jobs.expire_subscriptions())
