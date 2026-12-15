"""Example cases repo: a throwaway git repo in /tmp for trying the CLI.

The repo is git-initialized and committed, exactly like a real cases repo —
but it lives in /tmp and is meant to be deleted with `example-cases --clean`.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import case as case_mod

DEFAULT_REPO = Path("/tmp/osinator-examples")  # noqa: S108 — documented throwaway path, see GUIDE.md


def example_config_path(repo: Path) -> Path:
    return repo.with_name(repo.name + ".toml")


def example_audit_log_path(repo: Path) -> Path:
    return repo.with_name(repo.name + "-audit.jsonl")


def create_example_repo(repo: Path) -> Path:
    """Create a throwaway git cases repo with example cases.

    Raises FileExistsError if the repo already exists.
    """
    repo = Path(repo)
    if repo.exists():
        raise FileExistsError(f"already exists: {repo} (use --clean to remove it)")
    owner = os.environ.get("USER", "demo")

    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)

    # The guide's worked example: Acme investigation (tags, status, notes, attachment)
    acme = case_mod.new_case("Acme investigation", "acme.com", owner,
                             tags=["infra", "vpn"], status="open")
    case_mod.save_case(acme, repo)
    tmp_dir = Path(tempfile.mkdtemp())
    try:
        sample = tmp_dir / "acme-report.txt"
        sample.write_text("Acme investigation notes\n- passive DNS, RDAP, subdomain enumeration\n")
        case_mod.attach_file(acme, sample, repo)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    acme["notes"] = "Initial notes: passive DNS, RDAP, subdomain enumeration"
    case_mod.save_case(acme, repo)

    # a closed case and an archived case
    closed = case_mod.new_case("Example.com DNS sweep", "example.com", owner,
                              tags=["dns"], status="closed")
    case_mod.save_case(closed, repo)
    archived = case_mod.new_case("Suspicious domain", "malicious.example", owner,
                                tags=["phishing"], status="archived")
    case_mod.save_case(archived, repo)

    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Example", "-c", "user.email=example@example.com",
         "commit", "-q", "-m", "example cases"],
        cwd=repo, check=True,
    )

    # config pointing at the repo — written next to it, not inside it
    cfg = example_config_path(repo)
    cfg.write_text(
        f'cases_repo = "{repo}"\n'
        f'audit_log = "{example_audit_log_path(repo)}"\n'
        "[ethics]\n"
        "enabled = true\n"
        "[ethics.sources]\n"
        "dns = true\n"
    )
    return repo


def clean_example_repo(repo: Path) -> bool:
    """Remove the example repo, its config, and its audit log.

    Returns True if the repo existed and was removed.
    """
    repo = Path(repo)
    if not repo.exists():
        return False
    shutil.rmtree(repo)
    for p in (example_config_path(repo), example_audit_log_path(repo)):
        p.unlink(missing_ok=True)
    return True
