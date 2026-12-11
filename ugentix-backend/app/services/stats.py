"""Pure helpers (no database, no framework) so they can be unit-tested on their own."""
from datetime import datetime, timedelta

SEVERITIES = ("low", "medium", "high")
STATUSES = ("queued", "running", "completed", "failed")


def week_start(dt: datetime) -> datetime:
    """Monday 00:00 of the week containing dt."""
    day = dt.replace(hour=0, minute=0, second=0, microsecond=0)
    return day - timedelta(days=day.weekday())


def weekly_points(started: list[datetime], now: datetime, weeks: int = 6) -> list[dict]:
    """Simulations per week for the last `weeks` weeks (oldest first). Empty list when there are no simulations."""
    if not started:
        return []
    current = week_start(now)
    points = []
    for k in range(weeks):
        start = current - timedelta(weeks=weeks - 1 - k)
        value = sum(1 for s in started if week_start(s) == start)
        points.append({"label": f"{start.strftime('%b')} {start.day}", "value": value})
    return points


def count_by(values: list[str], keys: tuple) -> dict:
    out = {k: 0 for k in keys}
    for v in values:
        if v in out:
            out[v] += 1
    return out


def application_status(statuses: list[str]) -> str:
    """not_tested | testing | tested, derived from the application's simulations."""
    if any(s in ("queued", "running") for s in statuses):
        return "testing"
    return "tested" if statuses else "not_tested"
