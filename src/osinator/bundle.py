"""Evidence bundle: report + raw evidence + audit trail, as a zip.

Distinct from `case export` (a portable case bundle for the shared repo):
the evidence bundle is a self-contained investigation artifact — rendered
reports, the raw attachments, the case JSON, and the audit-log entries tied
to the case. The audit log stays local; bundling it is an explicit act by
whoever runs the command.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from . import audit as audit_mod
from . import case as case_mod
from . import report as report_mod


def build_bundle(case: dict, repo: Path, audit_log: Path, out_path: Path) -> Path:
    """Write the evidence bundle and return its path.

    Contents: ``report.md``, ``report.html``, ``case.json``,
    ``attachments/<sha256>`` for every recorded attachment, and
    ``audit.jsonl`` with the case's audit entries. Raises
    ``FileNotFoundError`` if a recorded attachment is missing from the repo.
    """
    out_path = Path(out_path)
    with zipfile.ZipFile(out_path, "w") as zf:
        zf.writestr("report.md", report_mod.render(case))
        zf.writestr("report.html", report_mod.render_html(case))
        zf.writestr("case.json", json.dumps(case, indent=2) + "\n")
        for a in case.get("attachments", []):
            p = case_mod.attachments_dir(repo) / a["sha256"]
            if not p.exists():
                raise FileNotFoundError(f"attachment missing: {a['sha256']} ({a['filename']})")
            zf.write(p, f"attachments/{a['sha256']}")
        entries = audit_mod.entries_for_case(audit_log, case["id"])
        zf.writestr("audit.jsonl", "".join(json.dumps(e) + "\n" for e in entries))
    return out_path