"""Mandatory audit logging. Every outbound query is logged before it fires.

Audit log is local-only (never in the shared case repo). It cannot be disabled —
only relocated via the audit_log config key.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path


def log(path: Path, *, action: str, source: str, query: str, detail: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now(UTC).isoformat(),
        "action": action,
        "source": source,
        "query": query,
        "detail": detail,
    }
    with path.open("a") as f:
        f.write(json.dumps(entry) + "\n")


def entries_for_case(path: Path, case_id: str) -> list[dict]:
    """Read the audit log and return entries tied to a case.

    Entries are tied to a case when their ``detail`` carries ``case=<id>``
    (set by BaseAdapter.run and preserved for query-error entries). Malformed
    lines are skipped; a missing log yields an empty list.
    """
    if not path.exists():
        return []
    marker = f"case={case_id}"
    out: list[dict] = []
    with path.open() as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if marker in str(entry.get("detail", "")):
                out.append(entry)
    return out
