"""Local tests for the CLI (typer CliRunner, temp config — no network)."""
from __future__ import annotations

from typer.testing import CliRunner

from osinator.cli import app

runner = CliRunner()


def _write_config(tmp_path, sources=None, cases_repo=None):
    sources = sources if sources is not None else {"dns": True}
    src_lines = "\n".join(f"{name} = {str(v).lower()}" for name, v in sources.items())
    repo = cases_repo if cases_repo is not None else tmp_path / "cases"
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        f'cases_repo = "{repo}"\n'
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


def _create_case(tmp_path, env, title, target, owner="alice"):
    result = runner.invoke(
        app,
        ["case", "new", "--title", title, "--target", target, "--owner", owner],
        env=env,
    )
    assert result.exit_code == 0
    return result.output.split("Created case")[1].split()[0].strip()


def test_case_search_filters(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    id_a = _create_case(tmp_path, env, "Alpha target", "alpha.com", owner="alice")
    _create_case(tmp_path, env, "Beta target", "beta.org", owner="bob")

    result = runner.invoke(app, ["case", "search", "--target", "alpha"], env=env)
    assert result.exit_code == 0
    assert "Alpha target" in result.output
    assert "Beta target" not in result.output

    result = runner.invoke(app, ["case", "search", "--owner", "bob"], env=env)
    assert result.exit_code == 0
    assert "Beta target" in result.output
    assert "Alpha target" not in result.output

    result = runner.invoke(app, ["case", "search", "--title", "alpha"], env=env)
    assert result.exit_code == 0
    assert "Alpha target" in result.output
    assert "Beta target" not in result.output

    result = runner.invoke(app, ["case", "search", "--id", id_a], env=env)
    assert result.exit_code == 0
    assert "Alpha target" in result.output
    assert "Beta target" not in result.output


def test_case_search_combined_and_no_match(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    _create_case(tmp_path, env, "Alpha target", "alpha.com", owner="alice")
    _create_case(tmp_path, env, "Beta target", "beta.org", owner="alice")

    result = runner.invoke(
        app, ["case", "search", "--target", "beta", "--owner", "alice"], env=env
    )
    assert result.exit_code == 0
    assert "Beta target" in result.output
    assert "Alpha target" not in result.output

    result = runner.invoke(
        app, ["case", "search", "--target", "beta", "--owner", "bob"], env=env
    )
    assert result.exit_code == 0
    assert "No cases found" in result.output


def test_case_search_json(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    _create_case(tmp_path, env, "Alpha target", "alpha.com", owner="alice")

    result = runner.invoke(app, ["case", "search", "--target", "alpha", "--json"], env=env)
    assert result.exit_code == 0
    import json

    data = json.loads(result.output)
    assert len(data) == 1
    assert data[0]["title"] == "Alpha target"
    assert data[0]["target"] == "alpha.com"


def test_case_new_with_tags_and_status(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(
        app,
        ["case", "new", "--title", "Tagged case", "--target", "example.com",
         "--tag", "infra", "--tag", "vpn", "--status", "closed"],
        env=env,
    )
    assert result.exit_code == 0
    case_id = result.output.split("Created case")[1].split()[0].strip()

    result = runner.invoke(app, ["case", "search", "--id", case_id, "--json"], env=env)
    import json

    data = json.loads(result.output)
    assert data[0]["status"] == "closed"
    assert data[0]["tags"] == ["infra", "vpn"]


def test_case_new_rejects_bad_status(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(
        app,
        ["case", "new", "--title", "T", "--target", "t.com", "--status", "bogus"],
        env=env,
    )
    assert result.exit_code == 2
    assert "status must be one of" in result.output


def test_case_search_by_tag(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    _create_case(tmp_path, env, "Alpha", "alpha.com", owner="alice")
    result = runner.invoke(
        app,
        ["case", "new", "--title", "Tagged", "--target", "beta.org", "--tag", "infra"],
        env=env,
    )
    assert result.exit_code == 0

    result = runner.invoke(app, ["case", "search", "--tag", "infra"], env=env)
    assert result.exit_code == 0
    assert "Tagged" in result.output
    assert "Alpha" not in result.output


def test_case_notes_set_append_clear_view(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Notes case", "example.com")

    result = runner.invoke(app, ["case", "notes", case_id], env=env)
    assert result.exit_code == 0
    assert "No notes" in result.output

    result = runner.invoke(app, ["case", "notes", case_id, "--set", "first line"], env=env)
    assert result.exit_code == 0

    result = runner.invoke(app, ["case", "notes", case_id, "--append", "second line"], env=env)
    assert result.exit_code == 0

    result = runner.invoke(app, ["case", "notes", case_id], env=env)
    assert result.exit_code == 0
    assert "first line" in result.output
    assert "second line" in result.output

    result = runner.invoke(app, ["case", "notes", case_id, "--clear"], env=env)
    assert result.exit_code == 0

    result = runner.invoke(app, ["case", "notes", case_id], env=env)
    assert result.exit_code == 0
    assert "No notes" in result.output


def test_case_notes_mutual_exclusion(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Notes case", "example.com")

    result = runner.invoke(app, ["case", "notes", case_id, "--set", "x", "--append", "y"], env=env)
    assert result.exit_code == 2

    result = runner.invoke(app, ["case", "notes", case_id, "--clear", "--set", "x"], env=env)
    assert result.exit_code == 2


def test_case_attach_and_list(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Attach case", "example.com")
    f = tmp_path / "evidence.txt"
    f.write_text("raw evidence content")

    result = runner.invoke(app, ["case", "attach", case_id, str(f)], env=env)
    assert result.exit_code == 0
    assert "Attached" in result.output

    result = runner.invoke(app, ["case", "attachments", case_id], env=env)
    assert result.exit_code == 0
    assert "evidence.txt" in result.output

    # re-attaching same content does not duplicate
    result = runner.invoke(app, ["case", "attach", case_id, str(f)], env=env)
    assert result.exit_code == 0
    result = runner.invoke(app, ["case", "attachments", case_id], env=env)
    assert result.output.count("evidence.txt") == 1


def test_case_attach_missing_file(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Attach case", "example.com")

    result = runner.invoke(app, ["case", "attach", case_id, str(tmp_path / "nope.txt")], env=env)
    assert result.exit_code == 1


def test_case_export_import_round_trip(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Export case", "example.com")
    f = tmp_path / "evidence.txt"
    f.write_text("raw evidence content")
    runner.invoke(app, ["case", "attach", case_id, str(f)], env=env)

    bundle = tmp_path / "bundle.zip"
    result = runner.invoke(app, ["case", "export", case_id, "--out", str(bundle)], env=env)
    assert result.exit_code == 0
    assert bundle.exists()

    # import into a second repo via a temp config
    cfg2 = _write_config(tmp_path / "second") if False else None
    # simpler: point OSINATOR_CONFIG at a second config in another dir
    second = tmp_path / "second"
    second.mkdir()
    cfg2 = _write_config(second)
    env2 = {"OSINATOR_CONFIG": str(cfg2)}
    result = runner.invoke(app, ["case", "import", str(bundle)], env=env2)
    assert result.exit_code == 0
    assert "Imported" in result.output

    result = runner.invoke(app, ["case", "list"], env=env2)
    assert "Export case" in result.output


def test_case_import_conflict_exits(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Conflict case", "example.com")

    bundle = tmp_path / "bundle.zip"
    result = runner.invoke(app, ["case", "export", case_id, "--out", str(bundle)], env=env)
    assert result.exit_code == 0

    result = runner.invoke(app, ["case", "import", str(bundle)], env=env)
    assert result.exit_code == 1
    assert "already exists" in result.output


def test_example_cases_creates_and_cleans(tmp_path):
    target = tmp_path / "examples"
    result = runner.invoke(app, ["example-cases", "--path", str(target)])
    assert result.exit_code == 0
    assert (target / ".git").exists()
    assert (target / "cases").exists()
    assert (target / "attachments").exists()
    cfg = target.with_name(target.name + ".toml")
    assert cfg.exists()
    assert "cases_repo" in cfg.read_text()

    result = runner.invoke(app, ["example-cases", "--clean", "--path", str(target)])
    assert result.exit_code == 0
    assert not target.exists()
    assert not cfg.exists()


def test_example_cases_refuses_to_overwrite(tmp_path):
    target = tmp_path / "examples"
    result = runner.invoke(app, ["example-cases", "--path", str(target)])
    assert result.exit_code == 0
    result = runner.invoke(app, ["example-cases", "--path", str(target)])
    assert result.exit_code == 1
    assert "already exists" in result.output


def test_doctor_fails_when_repo_missing(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["doctor"], env=env)
    assert result.exit_code == 1
    assert "FAIL" in result.output


def test_doctor_fails_when_repo_not_git(tmp_path):
    repo = tmp_path / "cases"
    repo.mkdir()
    cfg = _write_config(tmp_path, cases_repo=repo)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["doctor"], env=env)
    assert result.exit_code == 1
    assert "git repository" in result.output


def test_doctor_passes_with_valid_setup(git_cases_repo, tmp_path):
    cfg = _write_config(tmp_path, cases_repo=git_cases_repo)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["doctor"], env=env)
    assert result.exit_code == 0
    assert "All checks passed" in result.output


def test_doctor_warns_when_ethics_disabled(tmp_path):
    cfg = _write_config(tmp_path)
    text = cfg.read_text().replace("enabled = true", "enabled = false")
    cfg.write_text(text)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["doctor"], env=env)
    assert "ethics gate enabled" in result.output
    assert "WARN" in result.output


def _set_git_identity(monkeypatch):
    for var, val in {
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }.items():
        monkeypatch.setenv(var, val)


def test_repo_init_then_doctor_passes(tmp_path, monkeypatch):
    _set_git_identity(monkeypatch)
    repo = tmp_path / "cases"
    cfg = _write_config(tmp_path, cases_repo=repo)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["repo", "init"], env=env)
    assert result.exit_code == 0
    assert "initialized" in result.output
    assert (repo / ".git").exists()

    # doctor must pass once the cases repo is a git repo
    result = runner.invoke(app, ["doctor"], env=env)
    assert result.exit_code == 0
    assert "All checks passed" in result.output


def test_repo_init_with_remote_wires_origin(tmp_path, monkeypatch):
    import subprocess

    _set_git_identity(monkeypatch)
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    repo = tmp_path / "cases"
    cfg = _write_config(tmp_path, cases_repo=repo)
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["repo", "init", "--remote", str(remote)], env=env)
    assert result.exit_code == 0
    assert "origin" in result.output
    assert "push -u origin HEAD" in result.output
    url = subprocess.run(
        ["git", "-C", str(repo), "remote", "get-url", "origin"],
        capture_output=True, text=True, check=False,
    )
    assert url.stdout.strip() == str(remote)


def test_case_report_html_stdout(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Report case", "example.com")

    result = runner.invoke(app, ["case", "report", case_id, "--format", "html"], env=env)
    assert result.exit_code == 0
    assert "<!DOCTYPE html>" in result.output
    assert "Report case" in result.output


def test_case_report_html_out_file(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Report case", "example.com")

    out = tmp_path / "report.html"
    result = runner.invoke(app, ["case", "report", case_id, "--format", "html", "--out", str(out)], env=env)
    assert result.exit_code == 0
    assert out.exists()
    assert "<!DOCTYPE html>" in out.read_text()


def test_case_report_unknown_format_exits_2(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Report case", "example.com")

    result = runner.invoke(app, ["case", "report", case_id, "--format", "docx"], env=env)
    assert result.exit_code == 2


def test_case_report_pdf_without_weasyprint_exits_1(tmp_path):
    try:
        import weasyprint  # noqa: F401
    except ImportError:
        pass
    else:
        import pytest
        pytest.skip("weasyprint installed — error path not exercised")

    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Report case", "example.com")

    result = runner.invoke(app, ["case", "report", case_id, "--format", "pdf", "--out", str(tmp_path / "r.pdf")], env=env)
    assert result.exit_code == 1
    assert "weasyprint" in result.output


def test_case_report_csv_stdout(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "CSV case", "example.com")
    runner.invoke(app, ["case", "attach", case_id, str(_write_evidence(tmp_path))], env=env)

    result = runner.invoke(app, ["case", "report", case_id, "--format", "csv"], env=env)
    assert result.exit_code == 0
    assert "record_type,source,query,fetched_at,type,value,notes,data" in result.output


def test_case_report_csv_out_file(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "CSV case", "example.com")

    out = tmp_path / "report.csv"
    result = runner.invoke(app, ["case", "report", case_id, "--format", "csv", "--out", str(out)], env=env)
    assert result.exit_code == 0
    assert out.exists()
    assert out.read_text().startswith("record_type,")


def _write_evidence(tmp_path):
    f = tmp_path / "evidence.txt"
    f.write_text("raw evidence content")
    return f


def test_case_report_custom_template_option(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Template case", "example.com")
    tpl = tmp_path / "custom.md.j2"
    tpl.write_text("# {{ case.title }} / {{ case.target }}")

    result = runner.invoke(app, ["case", "report", case_id, "--template", str(tpl)], env=env)
    assert result.exit_code == 0
    assert "# Template case / example.com" in result.output


def test_case_report_config_template(tmp_path):
    repo = tmp_path / "cases"
    tpl = tmp_path / "custom.md.j2"
    tpl.write_text("# CONFIGURED: {{ case.title }}")
    cfg = _write_config(tmp_path, cases_repo=repo)
    cfg.write_text(cfg.read_text() + f'\n[report]\ntemplate = "{tpl}"\n')
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Config tpl", "example.com")

    result = runner.invoke(app, ["case", "report", case_id], env=env)
    assert result.exit_code == 0
    assert "# CONFIGURED: Config tpl" in result.output


def test_case_report_template_with_html_exits_2(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Template case", "example.com")
    tpl = tmp_path / "custom.md.j2"
    tpl.write_text("# {{ case.title }}")

    result = runner.invoke(app, ["case", "report", case_id, "--format", "html", "--template", str(tpl)], env=env)
    assert result.exit_code == 2
    assert "Markdown reports only" in result.output


def test_case_report_missing_template_exits_1(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Template case", "example.com")

    result = runner.invoke(app, ["case", "report", case_id, "--template", str(tmp_path / "nope.j2")], env=env)
    assert result.exit_code == 1
    assert "no such report template" in result.output


def test_case_bundle_contents(tmp_path):
    import zipfile

    from osinator import audit as audit_mod

    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Bundle case", "example.com")
    runner.invoke(app, ["case", "attach", case_id, str(_write_evidence(tmp_path))], env=env)
    # audit entries tied to the case (and one for another case, excluded)
    audit_mod.log(tmp_path / "audit.jsonl", action="query", source="dns", query="example.com", detail=f"case={case_id}")
    audit_mod.log(tmp_path / "audit.jsonl", action="query", source="dns", query="other.com", detail="case=deadbeef")

    out = tmp_path / "bundle.zip"
    result = runner.invoke(app, ["case", "bundle", case_id, "--out", str(out)], env=env)
    assert result.exit_code == 0
    assert out.exists()

    with zipfile.ZipFile(out) as zf:
        names = set(zf.namelist())
        assert "report.md" in names
        assert "report.html" in names
        assert "case.json" in names
        assert "audit.jsonl" in names
        attachments = [n for n in names if n.startswith("attachments/")]
        assert len(attachments) == 1
        assert "Bundle case" in zf.read("report.md").decode()
        audit_lines = zf.read("audit.jsonl").decode().strip().splitlines()
        assert len(audit_lines) == 1  # only this case's entries
        assert case_id in audit_lines[0]


def test_case_bundle_missing_attachment_exits_1(tmp_path):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Bundle case", "example.com")
    runner.invoke(app, ["case", "attach", case_id, str(_write_evidence(tmp_path))], env=env)
    # delete the stored attachment from the repo
    attachments = list((tmp_path / "cases" / "attachments").iterdir())
    attachments[0].unlink()

    result = runner.invoke(app, ["case", "bundle", case_id, "--out", str(tmp_path / "b.zip")], env=env)
    assert result.exit_code == 1
    assert "attachment missing" in result.output


def test_case_bundle_default_out_name(tmp_path, monkeypatch):
    cfg = _write_config(tmp_path)
    env = {"OSINATOR_CONFIG": str(cfg)}
    case_id = _create_case(tmp_path, env, "Bundle case", "example.com")
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["case", "bundle", case_id], env=env)
    assert result.exit_code == 0
    assert (tmp_path / f"{case_id}-bundle.zip").exists()
