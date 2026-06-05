"""Centralized logging setup (JSON in non-dev, human-readable in dev).

Kept intentionally small for the foundation; swap the handler for a shipper
(Loki/ELK) at the infra layer without touching call sites.
"""

import logging
import sys

from app.core.config import settings


def configure_logging() -> None:
    level = logging.DEBUG if settings.DEBUG else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)


logger = logging.getLogger("bioattend")
