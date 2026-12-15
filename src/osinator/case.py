"""Case files: JSON, schema-validated, stored in a separate configurable
git repository so team members can share via git."""
from __future__ import annotations

import hashlib
import json
import uuid
import zipfile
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


def export_case(case: dict, repo: Path, out_path: Path) -> Path:
    """Write a portable bundle: case.json + attachments/<sha256>."""
    out_path = Path(out_path)
    with zipfile.ZipFile(out_path, "w") as zf:
        zf.writestr("case.json", json.dumps(case, indent=2) + "\n")
        for a in case.get("attachments", []):
            p = attachments_dir(repo) / a["sha256"]
            if not p.exists():
                raise FileNotFoundError(
                    f"attachment missing: {a['sha256']} ({a['filename']})"
                )
            zf.write(p, f"attachments/{a['sha256']}")
    return out_path


def import_case(bundle_path: Path, repo: Path, *, force: bool = False) -> dict:
    """Extract a bundle into the repo. Validates the case against the schema,
    verifies attachment hashes, and refuses to overwrite an existing case
    unless force=True. Returns the imported case dict."""
    bundle_path = Path(bundle_path)
    if not bundle_path.is_file():
        raise FileNotFoundError(f"no such bundle: {bundle_path}")
    with zipfile.ZipFile(bundle_path) as zf:
        names = set(zf.namelist())
        if "case.json" not in names:
            raise ValueError("bundle is missing case.json")
        case = json.loads(zf.read("case.json"))
        validate(case)
        dest = case_path(repo, case["id"])
        if dest.exists() and not force:
            raise FileExistsError(f"case {case['id']} already exists in the repo")
        dest_dir = attachments_dir(repo)
        dest_dir.mkdir(parents=True, exist_ok=True)
        for a in case.get("attachments", []):
            member = f"attachments/{a['sha256']}"
            if member not in names:
                raise ValueError(f"bundle is missing attachment {a['sha256']} ({a['filename']})")
            data = zf.read(member)
            if hashlib.sha256(data).hexdigest() != a["sha256"]:
                raise ValueError(f"attachment hash mismatch: {a['sha256']}")
            (dest_dir / a["sha256"]).write_bytes(data)
    save_case(case, repo)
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
