from datetime import datetime, timezone


def utcnow() -> datetime:
    """Naive UTC datetime (stored that way in the database)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    """ISO 8601 with a trailing Z, as used in INTERFACES.md examples."""
    if dt is None:
        return None
    return dt.replace(microsecond=0).isoformat() + "Z"
