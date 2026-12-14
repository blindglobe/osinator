"""Timeline view — chronological evidence per case.

Derived from a case's evidence, never stored. Entries are sorted ascending
by fetched_at (UTC instant); entries with an unparseable timestamp are kept
at the end, in original order. The original evidence index is preserved so
the view can be traced back to the case file.
"""
from __future__ import annotations

from datetime import datetime, timezone


def _parse_ts(value: str) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def timeline_for_case(case: dict) -> list[dict]:
    """Return the case's evidence entries in chronological order.

    Each entry: {index, source, query, fetched_at}. Unparseable timestamps
    are kept at the end, in original order.
    """
    entries = []
    for i, ev in enumerate(case.get("evidence", [])):
        entries.append(
            {
                "index": i,
                "source": ev.get("source", ""),
                "query": ev.get("query", ""),
                "fetched_at": ev.get("fetched_at", ""),
                "ts": _parse_ts(ev.get("fetched_at", "")),
            }
        )

    def sort_key(entry):
        ts = entry["ts"]
        if ts is None:
            return (1, datetime.max.replace(tzinfo=timezone.utc), entry["index"])
        return (0, ts, entry["index"])

    entries.sort(key=sort_key)
    return [{k: v for k, v in e.items() if k != "ts"} for e in entries]
