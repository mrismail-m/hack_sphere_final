from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def created_at() -> Any:
    return Field(default_factory=utcnow)


def json_col(default: Any = None) -> Any:
    """A JSON column; `default` is a factory type such as `list` or `dict`, or None."""
    if default is None:
        return Field(default=None, sa_column=Column(JSON))
    return Field(default_factory=default, sa_column=Column(JSON))
