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
