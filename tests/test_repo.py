"""Local tests for the git workflow.

Uses a real temp git repo with a file:// bare remote — fully local, no network.
"""
from __future__ import annotations

import shutil
import subprocess

import pytest

from osinator import repo as repo_mod

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not available")


def _git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    return result


def _init_repo(path):
    path.mkdir(parents=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "user.name", "Test")


def test_status_clean(tmp_path):
    repo = tmp_path / "repo"
    _init_repo(repo)
    assert repo_mod.status(repo) == "clean"


def test_status_non_repo_raises(tmp_path):
    with pytest.raises(repo_mod.RepoError):
        repo_mod.status(tmp_path / "nonexistent")


def test_nothing_to_commit(tmp_path):
    repo = tmp_path / "repo"
    _init_repo(repo)
    assert repo_mod.commit_and_push(repo) == "nothing to commit"


def test_commit_and_push_round_trip(tmp_path):
    remote = tmp_path / "remote.git"
    subprocess.run(
        ["git", "init", "--bare", str(remote)], check=True, capture_output=True
    )
    work = tmp_path / "work"
    _init_repo(work)
    _git(work, "remote", "add", "origin", str(remote))

    (work / "cases").mkdir()
    (work / "cases" / "test.json").write_text("{}")

    result = repo_mod.commit_and_push(work, "initial")
    assert "nothing to commit" not in result

    log = _git(remote, "log", "--oneline", "main")
    assert "initial" in log.stdout

    # second change pushes cleanly
    (work / "cases" / "second.json").write_text("{}")
    repo_mod.commit_and_push(work, "second")
    log = _git(remote, "log", "--oneline", "main")
    assert "initial" in log.stdout
    assert "second" in log.stdout


def test_pull_up_to_date(tmp_path):
    remote = tmp_path / "remote.git"
    subprocess.run(
        ["git", "init", "--bare", str(remote)], check=True, capture_output=True
    )
    work = tmp_path / "work"
    _init_repo(work)
    _git(work, "remote", "add", "origin", str(remote))

    (work / "cases").mkdir()
    (work / "cases" / "test.json").write_text("{}")
    repo_mod.commit_and_push(work, "initial")

    assert "already up to date" in repo_mod.pull(work).lower()


@pytest.fixture
def git_identity(monkeypatch):
    """Provide a git identity so commits work in the test environment."""
    for var, val in {
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }.items():
        monkeypatch.setenv(var, val)


def test_init_repo_fresh(tmp_path, git_identity):
    repo = tmp_path / "cases"
    repo_mod.init_repo(repo)
    assert (repo / ".git").exists()
    assert (repo / "cases").is_dir()
    assert (repo / "attachments").is_dir()
    assert repo_mod.status(repo) == "clean"
    log = _git(repo, "log", "--oneline")
    assert "init: cases repo" in log.stdout


def test_init_repo_creates_missing_parents(tmp_path, git_identity):
    repo = tmp_path / "nested" / "cases"
    repo_mod.init_repo(repo)
    assert (repo / ".git").exists()


def test_init_repo_wires_remote_without_pushing(tmp_path, git_identity):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    repo = tmp_path / "cases"
    result = repo_mod.init_repo(repo, remote=str(remote))
    assert "origin" in result
    url = _git(repo, "remote", "get-url", "origin")
    assert url.stdout.strip() == str(remote)
    # Wiring a remote must NOT push — the bare remote still has no commits.
    log = subprocess.run(
        ["git", "-C", str(remote), "log", "--oneline"],
        capture_output=True, text=True, check=False,
    )
    assert log.returncode != 0


def test_init_repo_idempotent(tmp_path, git_identity):
    repo = tmp_path / "cases"
    repo_mod.init_repo(repo)
    second = repo_mod.init_repo(repo)
    assert "already initialized" in second
    assert repo_mod.status(repo) == "clean"
    log = _git(repo, "log", "--oneline")
    assert len(log.stdout.strip().splitlines()) == 1
