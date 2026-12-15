"""Git workflow for the shared cases repo.

The cases repo is a separate git repository configured via `cases_repo`.
This module wraps git so the CLI can status, pull, and commit+push it.
No network side effects happen unless you ask for them explicitly.
"""
from __future__ import annotations

import subprocess
from datetime import date
from pathlib import Path


class RepoError(RuntimeError):
    pass


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        raise RepoError("git not found on PATH") from None


def ensure_repo(repo: Path) -> None:
    if not repo.exists():
        raise RepoError(f"cases repo not found: {repo}")
    result = _git(repo, "rev-parse", "--is-inside-work-tree")
    if result.returncode != 0:
        raise RepoError(f"{repo} is not a git repository")


def status(repo: Path) -> str:
    """Human-readable status: clean, or the list of changed paths."""
    ensure_repo(repo)
    result = _git(repo, "status", "--porcelain")
    if result.returncode != 0:
        raise RepoError(result.stderr.strip() or "git status failed")
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        return "clean"
    return "\n".join(lines)


def pull(repo: Path) -> str:
    """Fast-forward pull. Never rebases or merges implicitly."""
    ensure_repo(repo)
    result = _git(repo, "pull", "--ff-only")
    if result.returncode == 0:
        return result.stdout.strip() or "already up to date"
    # Fresh repos may lack upstream tracking — pull the current branch explicitly.
    branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch and branch != "HEAD":
        result = _git(repo, "pull", "--ff-only", "origin", branch)
    if result.returncode != 0:
        raise RepoError(result.stderr.strip() or "git pull failed")
    return result.stdout.strip() or "already up to date"


def commit_and_push(repo: Path, message: str | None = None) -> str:
    """Commit local changes (if any) and push. Returns a human-readable result."""
    ensure_repo(repo)
    result = _git(repo, "status", "--porcelain")
    if result.returncode != 0:
        raise RepoError(result.stderr.strip() or "git status failed")
    if not result.stdout.strip():
        return "nothing to commit"

    result = _git(repo, "add", "-A")
    if result.returncode != 0:
        raise RepoError(result.stderr.strip() or "git add failed")

    msg = message or f"update cases ({date.today().isoformat()})"
    result = _git(repo, "commit", "-m", msg)
    if result.returncode != 0:
        raise RepoError(result.stderr.strip() or "git commit failed")

    result = _git(repo, "push")
    if result.returncode != 0:
        raise RepoError(result.stderr.strip() or "git push failed")
    return result.stdout.strip() or "pushed"
