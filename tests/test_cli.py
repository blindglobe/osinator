"""Local tests for the CLI (typer CliRunner, temp config — no network)."""
from __future__ import annotations

from typer.testing import CliRunner

from osinator.cli import app

runner = CliRunner()


def _write_config(tmp_path, sources=None):
    sources = sources if sources is not None else {"dns": True}
    src_lines = "\n".join(f"{name} = {str(v).lower()}" for name, v in sources.items())
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        f'cases_repo = "{tmp_path}/cases"\n'
        f'audit_log = "{tmp_path}/audit.jsonl"\n'
        "[ethics]\n"
        "enabled = true\n"
        "[ethics.sources]\n"
        f"{src_lines}\n"
    )
    return cfg


def test_config_show(tmp_path):
    cfg = _write_config(tmp_path)
    result = runner.invoke(app, ["config", "show"], env={"OSINATOR_CONFIG": str(cfg)})
    assert result.exit_code == 0
    assert "cases_repo" in result.output


def test_case_new_and_list(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(
        app,
        ["case", "new", "--title", "Test case", "--target", "example.com"],
        env=env,
    )
    assert result.exit_code == 0
    assert "Created case" in result.output

    result = runner.invoke(app, ["case", "list"], env=env)
    assert result.exit_code == 0
    assert "Test case" in result.output


def test_lookup_ethics_gate(tmp_path):
    cfg = _write_config(tmp_path, sources={})
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(
        app, ["lookup", "--source", "dns", "--query", "example.com"], env=env
    )
    assert result.exit_code == 3


def test_lookup_unknown_source(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(
        app, ["lookup", "--source", "nonexistent", "--query", "x"], env=env
    )
    assert result.exit_code == 2


def test_repo_status_missing_repo(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text(f'cases_repo = "{tmp_path}/nonexistent"\n')
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["repo", "status"], env=env)
    assert result.exit_code == 1


def test_repo_status_clean(tmp_path):
    repo = tmp_path / "cases"
    repo.mkdir()
    import subprocess

    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    cfg = _write_config(tmp_path)
    # rewrite cases_repo to the real git repo
    cfg.write_text(cfg.read_text().replace(f'{tmp_path}/cases', str(repo)))
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["repo", "status"], env=env)
    assert result.exit_code == 0
    assert "clean" in result.output


def test_extract_with_text_argument(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(
        app, ["extract", "Contact alice@acme.example.com at https://acme.example.com/login"], env=env
    )
    assert result.exit_code == 0
    assert "alice@acme.example.com" in result.output
    assert "acme.example.com" in result.output


def test_extract_with_file_and_json(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    notes = tmp_path / "notes.txt"
    notes.write_text("IP 203.0.113.10")
    result = runner.invoke(
        app, ["extract", "--file", str(notes), "--json"], env=env
    )
    assert result.exit_code == 0
    import json

    data = json.loads(result.output)
    assert data["ips"] == ["203.0.113.10"]


def test_extract_file_url_fetches(tmp_path, monkeypatch):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    monkeypatch.setattr(
        "osinator.extract.fetch_url",
        lambda url, **kwargs: "Contact bob@other.test.net",
    )
    result = runner.invoke(
        app, ["extract", "--file", "https://example.com/page"], env=env
    )
    assert result.exit_code == 0
    assert "bob@other.test.net" in result.output


def test_extract_no_source_exits_2(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["extract"], env=env)
    assert result.exit_code == 2


def test_extract_missing_file_exits_1(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(
        app, ["extract", "--file", str(tmp_path / "nope.txt")], env=env
    )
    assert result.exit_code == 1


def test_case_entities_dedup_with_provenance(tmp_path):
    from osinator import case as case_mod

    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(
        app,
        ["case", "new", "--title", "T", "--target", "example.com"],
        env=env,
    )
    assert result.exit_code == 0
    case_id = result.output.split("Created case")[1].split()[0].strip()

    from osinator import config as config_mod

    cfg_obj = config_mod.load(cfg)
    case = case_mod.load_case(case_id, cfg_obj.cases_repo)
    case_mod.append_evidence(
        case,
        source="subdomains",
        query="example.com",
        data={"query": "example.com", "subdomains": ["www.example.com", "api.example.com"]},
    )
    case_mod.save_case(case, cfg_obj.cases_repo)

    result = runner.invoke(app, ["case", "entities", case_id], env=env)
    assert result.exit_code == 0
    assert "example.com" in result.output
    assert "api.example.com" in result.output
    assert "subdomains" in result.output

    result = runner.invoke(app, ["case", "entities", case_id, "--json"], env=env)
    assert result.exit_code == 0
    assert '"value": "example.com"' in result.output


def test_version_option():
    from osinator import __version__

    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert f"osinator {__version__}" in result.output


def test_version_subcommand():
    from osinator import __version__

    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert f"osinator {__version__}" in result.output


def test_help_shows_version():
    from osinator import __version__

    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert f"v{__version__}" in result.output
