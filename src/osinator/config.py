"""Configuration loading.

Config lives in ~/.config/osinator/config.toml (XDG), overridable via
OSINATOR_CONFIG. API keys are never stored here — the config only names an
environment variable to read them from. If no env var is configured, keys
fall back to the OS keyring (see osinator.keys).
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import keys

APP_NAME = "osinator"


def default_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / APP_NAME / "config.toml"


def default_audit_log() -> Path:
    xdg = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "state"
    return base / APP_NAME / "audit.jsonl"


def default_provenance_dir() -> Path:
    xdg = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "state"
    return base / APP_NAME / "provenance"


@dataclass
class Ethics:
    enabled: bool = True
    sources: dict[str, bool] = field(default_factory=dict)  # per-source opt-in


@dataclass
class Config:
    path: Path
    cases_repo: Path | None = None
    audit_log: Path = field(default_factory=default_audit_log)
    provenance_dir: Path = field(default_factory=default_provenance_dir)
    ethics: Ethics = field(default_factory=Ethics)
    api_keys: dict[str, str] = field(default_factory=dict)  # name -> env var name
    report_template: Path | None = None  # custom Jinja2 Markdown template

    def api_key(self, name: str) -> str | None:
        """Resolve an API key: configured env var first, then the OS keyring."""
        env = self.api_keys.get(name)
        if env:
            value = os.environ.get(env)
            if value:
                return value
        return keys.get_key(name)


def load(path: Path | None = None) -> Config:
    p = path or Path(os.environ.get("OSINATOR_CONFIG", default_config_path()))
    if not p.exists():
        return Config(path=p)
    data = tomllib.loads(p.read_text())

    ethics_raw = data.get("ethics", {})
    ethics = Ethics(
        enabled=ethics_raw.get("enabled", True),
        sources=dict(ethics_raw.get("sources", {})),
    )

    cases_repo = data.get("cases_repo")
    audit = data.get("audit_log")
    provenance = data.get("provenance_dir")
    report = data.get("report", {})
    template = report.get("template")

    return Config(
        path=p,
        cases_repo=Path(cases_repo).expanduser() if cases_repo else None,
        audit_log=Path(audit).expanduser() if audit else default_audit_log(),
        provenance_dir=Path(provenance).expanduser() if provenance else default_provenance_dir(),
        ethics=ethics,
        api_keys=dict(data.get("api_keys", {})),
        report_template=Path(template).expanduser() if template else None,
    )


EXAMPLE_CONFIG = """\
# osinator configuration
# Cases are stored as JSON files in a separate git repository for team sharing.
# Example: cases_repo = "/Users/you/osinator-cases"
cases_repo = "/path/to/osinator-cases"

# Audit log (mandatory, local-only). Override to relocate.
# audit_log = "/path/to/audit.jsonl"

# Provenance model sidecar (local-only, derived data — rebuilt on demand).
# provenance_dir = "/path/to/provenance"

# Custom Markdown report template (Jinja2; context: `case`). HTML/PDF always
# use the built-in templates.
# [report]
# template = "/path/to/report-template.md.j2"

[ethics]
enabled = true

# Per-source opt-in. A source runs only if enabled AND listed true here.
[ethics.sources]
dns = true
# rdap = true
# subdomains = true
# asn-geo = true
# urlhaus = true   # opt in after `osinator config set-key urlhaus`
# otx = true
# github = true
# breach-db = true   # opt in after `osinator config set-key hibp`
"""
