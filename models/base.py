"""Declarative base shared by all ORM models."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """All models inherit from this class so that one call can create every table."""


def now() -> datetime:
    """Timestamp helper (local time, no microseconds) used for created/updated columns."""
    return datetime.now().replace(microsecond=0)
