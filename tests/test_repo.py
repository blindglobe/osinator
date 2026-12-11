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
