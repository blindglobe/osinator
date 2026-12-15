"""Case files: JSON, schema-validated, stored in a separate configurable
git repository so team members can share via git."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

import jsonschema


def load_schema() -> dict:
    return json.loads(
        resources.files("osinator").joinpath("schema/case.schema.json").read_text()
    )


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


STATUSES = ("open", "closed", "archived")


def new_case(
    title: str,
    target: str,
    owner: str,
    *,
    tags: list[str] | None = None,
    status: str = "open",
) -> dict:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}, got {status!r}")
    now = now_iso()
    return {
        "id": uuid.uuid4().hex[:8],
        "title": title,
        "target": target,
        "owner": owner,
        "created_at": now,
        "updated_at": now,
        "tags": sorted(set(tags or [])),
        "status": status,
        "notes": "",
        "attachments": [],
        "entities": [],
        "evidence": [],
    }


def validate(case: dict) -> dict:
    jsonschema.validate(case, load_schema())
    return case


def case_path(repo: Path, case_id: str) -> Path:
    return repo / "cases" / f"{case_id}.json"


def save_case(case: dict, repo: Path) -> Path:
    validate(case)
    p = case_path(repo, case["id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(case, indent=2) + "\n")
    return p


def load_case(case_id: str, repo: Path) -> dict:
    p = case_path(repo, case_id)
    return validate(json.loads(p.read_text()))


def list_cases(repo: Path) -> list[dict]:
    cases_dir = repo / "cases"
    if not cases_dir.exists():
        return []
    out = []
    for p in sorted(cases_dir.glob("*.json")):
        try:
            out.append(validate(json.loads(p.read_text())))
        except Exception:
            continue  # skip malformed files; don't hide them silently in the UI
    return out


def attachments_dir(repo: Path) -> Path:
    return repo / "attachments"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def attach_file(case: dict, path: Path, repo: Path) -> dict:
    """Content-address a file into the repo's attachments/ dir and record it
    on the case. Deduped by hash: attaching the same content twice reuses the
    stored file and records a new entry only if not already attached."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"no such file: {path}")
    sha = sha256_file(path)
    size = path.stat().st_size
    dest_dir = attachments_dir(repo)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / sha
    if not dest.exists():
        dest.write_bytes(path.read_bytes())
    record = {"sha256": sha, "filename": path.name, "size": size, "attached_at": now_iso()}
    existing = case.get("attachments", [])
    if not any(a["sha256"] == sha for a in existing):
        case.setdefault("attachments", []).append(record)
        case["updated_at"] = now_iso()
    return record


def append_evidence(case: dict, *, source: str, query: str, data: dict) -> dict:
    case["evidence"].append(
        {"source": source, "query": query, "fetched_at": now_iso(), "data": data}
    )
    case["updated_at"] = now_iso()
    return case


def search_cases(
    cases: list[dict],
    *,
    target: str | None = None,
    owner: str | None = None,
    title: str | None = None,
    case_id: str | None = None,
    tags: list[str] | None = None,
) -> list[dict]:
    """Filter cases. `case_id` is exact; `target`/`owner`/`title` are
    case-insensitive substring matches; `tags` is a case-insensitive exact
    match on each listed tag (a case must carry all of them — AND).
    All filters combine (AND)."""
    out = []
    for c in cases:
        if case_id is not None and c["id"] != case_id:
            continue
        if owner is not None and owner.lower() not in c["owner"].lower():
            continue
        if title is not None and title.lower() not in c["title"].lower():
            continue
        if target is not None and target.lower() not in c["target"].lower():
            continue
        if tags:
            case_tags = {t.lower() for t in c.get("tags", [])}
            if not all(t.lower() in case_tags for t in tags):
                continue
        out.append(c)
    return out
