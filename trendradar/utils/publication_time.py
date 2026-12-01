"""Parse source publication dates without inventing a time zone or instant."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True)
class PublicationTime:
    instant: datetime | None
    timezone_name: str | None
    raw: str | None
    status: str


def parse_publication_time(
    raw: str | None, default_timezone: str | None = None
) -> PublicationTime:
    """Return an aware UTC instant only when the source time is unambiguous.

    The original value is retained even when parsing fails. A configured timezone
    is used only for a naive datetime, and DST gaps and folds remain unknown.
    """
    unknown = PublicationTime(None, None, raw, "unknown")
    if not raw or not raw.strip():
        return unknown
    value = raw.strip()
    # Date-only values have no known time of day.
    if not re.search(r"[Tt ]\d{2}:?\d{2}", value):
        return unknown
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (ValueError, TypeError, OverflowError):
            return unknown
    if parsed.tzinfo is not None and parsed.utcoffset() is not None:
        return PublicationTime(parsed.astimezone(UTC), None, raw, "exact")
    if not default_timezone:
        return unknown
    try:
        zone = ZoneInfo(default_timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return unknown
    candidates = []
    for fold in (0, 1):
        aware = parsed.replace(tzinfo=zone, fold=fold)
        instant = aware.astimezone(UTC)
        if instant.astimezone(zone).replace(tzinfo=None) == parsed:
            candidates.append(instant)
    if not candidates or len(set(candidates)) != 1:
        return unknown
    return PublicationTime(candidates[0], default_timezone, raw, "assumed")


def publication_labels(raw, timezone_name=None):
    """Return source-local and Beijing publication labels for display."""
    info = parse_publication_time(raw, timezone_name)
    beijing = (
        info.instant.astimezone(ZoneInfo("Asia/Shanghai")).isoformat()
        if info.instant
        else ""
    )
    local = raw or ""
    if info.instant and timezone_name:
        try:
            local = info.instant.astimezone(ZoneInfo(timezone_name)).isoformat()
        except (ValueError, ZoneInfoNotFoundError):
            pass
    return {"published_local": local, "published_beijing": beijing}


def publication_display(raw, timezone_name=None):
    labels = publication_labels(raw, timezone_name)
    if not labels["published_beijing"]:
        return labels["published_local"]
    return (
        f"来源时间 {labels['published_local']} · 北京时间 {labels['published_beijing']}"
    )
