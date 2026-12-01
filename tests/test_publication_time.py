from datetime import datetime, timezone

from trendradar.utils.publication_time import parse_publication_time


def test_explicit_offset_is_exact_and_preserves_source():
    raw = '2026-12-01T08:00:00-05:00'
    result = parse_publication_time(raw)
    assert result.instant == datetime(2026, 12, 1, 13, tzinfo=timezone.utc)
    assert (result.status, result.raw, result.timezone_name) == ('exact', raw, None)


def test_naive_time_requires_timezone():
    assert parse_publication_time('2026-12-01T08:00:00').status == 'unknown'
    assert parse_publication_time('2026-12-01').instant is None


def test_configured_timezone_and_dst_boundaries():
    result = parse_publication_time('2026-12-01T08:00:00', 'America/New_York')
    assert result.instant == datetime(2026, 12, 1, 13, tzinfo=timezone.utc)
    assert result.status == 'assumed'
    assert parse_publication_time('2026-03-08T02:30:00', 'America/New_York').instant is None
    assert parse_publication_time('2026-11-01T01:30:00', 'America/New_York').instant is None
