"""Worked examples from GUIDE.md, run against a throwaway git cases repo
(git_cases_repo fixture). The guide shows the same commands — keep the two
in sync."""
from __future__ import annotations

from typer.testing import CliRunner

from osinator.cli import app

runner = CliRunner()


def _env(repo, tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        f'cases_repo = "{repo}"\n'
        f'audit_log = "{tmp_path}/audit.jsonl"\n'
        "[ethics]\n"
        "enabled = true\n"
        "[ethics.sources]\n"
        "dns = true\n"
    )
    return {"OSINATOR_CONFIG": str(cfg)}


def test_guide_worked_example(git_cases_repo, tmp_path):
    env = _env(git_cases_repo, tmp_path)

    # create a case with tags, status, and notes
    result = runner.invoke(
        app,
        ["case", "new", "--title", "Acme investigation", "--target", "acme.com",
         "--tag", "infra", "--tag", "vpn", "--status", "open"],
        env=env,
    )
    assert result.exit_code == 0
    case_id = result.output.split("Created case")[1].split()[0].strip()

    # attach a raw evidence file (content-addressed)
    evidence = tmp_path / "acme-report.txt"
    evidence.write_text("Acme investigation notes\n")
    result = runner.invoke(app, ["case", "attach", case_id, str(evidence)], env=env)
    assert result.exit_code == 0
    assert "Attached" in result.output

    # notes
    result = runner.invoke(app, ["case", "notes", case_id, "--set", "Initial notes"], env=env)
    assert result.exit_code == 0

    # search by tag
    result = runner.invoke(app, ["case", "search", "--tag", "infra"], env=env)
    assert result.exit_code == 0
    assert "Acme investigation" in result.output

    # export a portable bundle
    bundle = tmp_path / "bundle.zip"
    result = runner.invoke(app, ["case", "export", case_id, "--out", str(bundle)], env=env)
    assert result.exit_code == 0
    assert bundle.exists()

    # import it into a fresh repo (the guide's second-machine flow)
    second_repo = tmp_path / "second"
    second_repo.mkdir()
    cfg2 = tmp_path / "config2.toml"
    cfg2.write_text(
        f'cases_repo = "{second_repo}"\n'
        f'audit_log = "{tmp_path}/audit2.jsonl"\n'
        "[ethics]\n"
        "enabled = true\n"
        "[ethics.sources]\n"
        "dns = true\n"
    )
    result = runner.invoke(app, ["case", "import", str(bundle)], env={"OSINATOR_CONFIG": str(cfg2)})
    assert result.exit_code == 0
    assert "Imported" in result.output

    result = runner.invoke(app, ["case", "list"], env={"OSINATOR_CONFIG": str(cfg2)})
    assert "Acme investigation" in result.output



def test_git_repo_structure_for_examples(git_cases_repo):
    """The fixture leaves a usable, git-initialized repo — the shape the
    guide's examples assume (cases/ + attachments/ + git metadata)."""
    import subprocess

    assert (git_cases_repo / ".git").exists()
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=git_cases_repo, capture_output=True, text=True, check=True,
    )
    assert status.returncode == 0
