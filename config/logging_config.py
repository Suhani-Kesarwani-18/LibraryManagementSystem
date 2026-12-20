"""Configures Python logging (file + console)."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from config import settings


def setup_logging() -> None:
    """Create the log folder and attach a rotating file handler (idempotent)."""
    settings.LOG_DIR.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if any(getattr(h, "_lms_handler", False) for h in root.handlers):
        return
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")

    file_handler = RotatingFileHandler(
        settings.LOG_DIR / "library.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    file_handler._lms_handler = True  # type: ignore[attr-defined]

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    console._lms_handler = True  # type: ignore[attr-defined]

    root.addHandler(file_handler)
    root.addHandler(console)
