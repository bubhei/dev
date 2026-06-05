"""Celery application and beat schedule.

Beat cadence mirrors the PRD: events resolved ~every minute, notifications batched
every 5 minutes (§3.8), absence sweeps every 5 minutes (§3.7), subscription
expiry checked daily (§3.11). Run with:

    celery -A app.worker.celery_app worker --loglevel=info
    celery -A app.worker.celery_app beat   --loglevel=info
"""

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "bioattend",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_track_started=True,
    task_time_limit=300,
    timezone="UTC",
    beat_schedule={
        "process-attendance-events": {"task": "jobs.process_events", "schedule": 60.0},
        "dispatch-notifications": {"task": "jobs.dispatch", "schedule": 300.0},
        "absence-sweeps": {"task": "jobs.sweep_due", "schedule": 300.0},
        "expire-subscriptions": {
            "task": "jobs.expire_subscriptions",
            "schedule": crontab(hour=1, minute=0),
        },
    },
)

# Import tasks so they register with this app instance.
from app.worker import tasks  # noqa: E402,F401
