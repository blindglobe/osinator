"""Local tests for config loading and key resolution."""
from __future__ import annotations

from pathlib import Path

from osinator import config as config_mod


def test_load_defaults(tmp_path, monkeypatch):
    monkeypatch.delenv("OSINATOR_CONFIG", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg = config_mod.load()
    assert cfg.cases_repo is None
    assert cfg.ethics.enabled is True
    assert cfg.ethics.sources == {}


def test_load_from_file(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(
        'cases_repo = "/tmp/cases"\n'
        'audit_log = "/tmp/audit.jsonl"\n'
        "[ethics]\n"
        "enabled = true\n"
        "[ethics.sources]\n"
        "dns = true\n"
        "[api_keys]\n"
        'hibp = "HIBP_API_KEY"\n'
    )
    cfg = config_mod.load(p)
    assert cfg.cases_repo == Path("/tmp/cases")
    assert cfg.audit_log == Path("/tmp/audit.jsonl")
    assert cfg.ethics.sources == {"dns": True}
    assert cfg.api_keys == {"hibp": "HIBP_API_KEY"}


def test_api_key_env_var_wins(tmp_path, monkeypatch, fake_keyring):
    p = tmp_path / "config.toml"
    p.write_text('[api_keys]\nhibp = "HIBP_API_KEY"\n')
    cfg = config_mod.load(p)
    monkeypatch.setenv("HIBP_API_KEY", "env-value")
    fake_keyring.set_password("osinator", "hibp", "keyring-value")
    assert cfg.api_key("hibp") == "env-value"


def test_api_key_falls_back_to_keyring(tmp_path, monkeypatch, fake_keyring):
    p = tmp_path / "config.toml"
    p.write_text('[api_keys]\nhibp = "HIBP_API_KEY"\n')
    cfg = config_mod.load(p)
    monkeypatch.delenv("HIBP_API_KEY", raising=False)
    fake_keyring.set_password("osinator", "hibp", "keyring-value")
    assert cfg.api_key("hibp") == "keyring-value"


def test_api_key_none_when_absent(tmp_path, monkeypatch, fake_keyring):
    p = tmp_path / "config.toml"
    p.write_text('[api_keys]\nhibp = "HIBP_API_KEY"\n')
    cfg = config_mod.load(p)
    monkeypatch.delenv("HIBP_API_KEY", raising=False)
    assert cfg.api_key("hibp") is None


def test_report_template_loaded(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(
        'cases_repo = "/tmp/cases"\n'
        '[report]\n'
        'template = "/tmp/tpl.md.j2"\n'
    )
    cfg = config_mod.load(p)
    assert cfg.report_template == Path("/tmp/tpl.md.j2")


def test_report_template_default_none(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text('cases_repo = "/tmp/cases"\n')
    cfg = config_mod.load(p)
    assert cfg.report_template is None
