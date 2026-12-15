"""Environment/config sanity check — `osinator doctor`.

Local-only, no network. Each check is a (name, ok, detail, hard) tuple;
hard failures make the command exit 1. Warnings never fail the run.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import dataclass

from . import case as case_mod
from . import config as config_mod
from . import repo as repo_mod


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    hard: bool = True


def _python_version() -> Check:
    ok = sys.version_info >= (3, 14)
    return Check("Python >= 3.14", ok, sys.version.split()[0], hard=True)


def _git_available() -> Check:
    found = shutil.which("git")
    return Check("git on PATH", bool(found), found or "not found", hard=True)


def _config() -> tuple[config_mod.Config | None, Check]:
    try:
        cfg = config_mod.load()
    except Exception as exc:  # noqa: BLE001 — any config failure is a hard config error
        return None, Check("config file parses", False, str(exc), hard=True)
    if not cfg.path.exists():
        return cfg, Check("config file", True, f"{cfg.path} (not found — using defaults)", hard=False)
    return cfg, Check("config file", True, str(cfg.path), hard=False)


def _cases_repo(cfg) -> list[Check]:
    if cfg.cases_repo is None:
        return [Check("cases_repo configured", False,
                      "not configured — run `osinator config init`", hard=True)]
    checks = []
    if not cfg.cases_repo.exists():
        checks.append(Check("cases_repo exists", False, str(cfg.cases_repo), hard=True))
        return checks
    checks.append(Check("cases_repo exists", True, str(cfg.cases_repo), hard=True))
    try:
        repo_mod.ensure_repo(cfg.cases_repo)
        checks.append(Check("cases repo is a git repository", True, str(cfg.cases_repo), hard=True))
    except repo_mod.RepoError as exc:
        checks.append(Check("cases repo is a git repository", False, str(exc), hard=True))
    return checks


def _audit_log(cfg) -> Check:
    parent = cfg.audit_log.parent
    if parent.exists():
        ok = os.access(parent, os.W_OK)
        return Check("audit log parent writable", ok, str(parent), hard=True)
    ancestor = parent
    while not ancestor.exists() and ancestor.parent != ancestor:
        ancestor = ancestor.parent
    ok = os.access(ancestor, os.W_OK)
    return Check("audit log parent writable", ok,
                 f"{parent} (will be created on first lookup)", hard=ok)


def _ethics(cfg) -> list[Check]:
    checks = []
    checks.append(Check("ethics gate enabled", cfg.ethics.enabled,
                        "enabled" if cfg.ethics.enabled else "DISABLED — lookups exit 3",
                        hard=False))
    opted_in = [n for n, v in cfg.ethics.sources.items() if v]
    checks.append(Check("at least one source opted in", bool(opted_in),
                        ", ".join(opted_in) if opted_in else "none — no lookups will run",
                        hard=False))
    return checks


def _api_keys(cfg) -> list[Check]:
    checks = []
    for name in sorted(cfg.api_keys):
        value = cfg.api_key(name)
        checks.append(Check(f"API key '{name}'", bool(value),
                            "resolved" if value else "not set (env var or keyring)",
                            hard=False))
    if not cfg.api_keys:
        checks.append(Check("API keys", True, "none configured", hard=False))
    return checks


def _case_files(cfg) -> Check:
    if cfg.cases_repo is None or not (cfg.cases_repo / "cases").exists():
        return Check("case files validate", True, "no cases directory", hard=False)
    invalid = []
    total = 0
    for p in sorted((cfg.cases_repo / "cases").glob("*.json")):
        total += 1
        try:
            case_mod.validate(json.loads(p.read_text()))
        except Exception:  # noqa: BLE001 — any validation failure marks the file invalid
            invalid.append(p.name)
    detail = f"{total - len(invalid)}/{total} valid"
    if invalid:
        detail += f" — invalid: {', '.join(invalid)}"
    return Check("case files validate", not invalid, detail, hard=False)


def _repo_status(cfg) -> Check:
    if cfg.cases_repo is None:
        return Check("repo status", True, "no repo configured", hard=False)
    try:
        repo_mod.ensure_repo(cfg.cases_repo)
        status = repo_mod.status(cfg.cases_repo)
    except repo_mod.RepoError as exc:
        return Check("repo status", False, str(exc), hard=False)
    return Check("repo status", True, status if status != "clean" else "clean", hard=False)


def run() -> tuple[list[Check], bool]:
    checks: list[Check] = [_python_version(), _git_available()]
    cfg, config_check = _config()
    checks.append(config_check)
    if cfg is None:
        return checks, False
    checks.extend(_cases_repo(cfg))
    checks.append(_audit_log(cfg))
    checks.extend(_ethics(cfg))
    checks.extend(_api_keys(cfg))
    checks.append(_case_files(cfg))
    checks.append(_repo_status(cfg))
    hard_fail = any(c.hard and not c.ok for c in checks)
    return checks, not hard_fail
