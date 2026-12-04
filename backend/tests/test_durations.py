from datetime import UTC, datetime, timedelta, timezone

from backend.durations import as_utc, elapsed_seconds, recorded_duration_seconds


def test_as_utc_preserves_none():
    assert as_utc(None) is None


def test_as_utc_treats_naive_as_utc():
    naive = datetime(2026, 1, 1, 12, 0, 0)
    assert as_utc(naive) == datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def test_as_utc_converts_other_timezones():
    value = datetime(2026, 1, 1, 9, 0, 0, tzinfo=timezone(timedelta(hours=-3)))
    assert as_utc(value) == datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def test_elapsed_seconds_never_negative():
    end = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    start = end + timedelta(minutes=5)
    assert elapsed_seconds(start, end) == 0


def test_elapsed_seconds_handles_naive_values():
    start = datetime(2026, 1, 1, 12, 0, 0)
    end = datetime(2026, 1, 1, 12, 1, 30)
    assert elapsed_seconds(start, end) == 90


def test_recorded_duration_uses_stored_value_when_closed():
    start = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    end = start + timedelta(minutes=10)
    assert recorded_duration_seconds(start, end, 600) == 600


def test_recorded_duration_uses_elapsed_when_open():
    start = datetime.now(UTC) - timedelta(seconds=30)
    assert recorded_duration_seconds(start, None, 0) >= 30


def test_recorded_duration_keeps_larger_stored_value_when_open():
    start = datetime.now(UTC) - timedelta(seconds=5)
    assert recorded_duration_seconds(start, None, 120) == 120
