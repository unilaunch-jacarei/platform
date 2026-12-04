from datetime import UTC, datetime


def as_utc(value: datetime | None) -> datetime | None:
    """Treat timestamps loaded without an offset as UTC, including on SQLite."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def elapsed_seconds(started_at: datetime, ended_at: datetime) -> int:
    started = as_utc(started_at)
    ended = as_utc(ended_at)
    if started is None or ended is None:
        return 0
    return max(0, int((ended - started).total_seconds()))


def recorded_duration_seconds(
    started_at: datetime, ended_at: datetime | None, duration_seconds: int
) -> int:
    if ended_at is not None:
        return duration_seconds
    return max(duration_seconds, elapsed_seconds(started_at, datetime.now(UTC)))
