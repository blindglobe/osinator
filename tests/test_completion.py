"""Local tests for shell completion (no network).

Typer ships `--install-completion` / `--show-completion` out of the box. These
tests verify the completion protocol actually emits candidates for bash and
zsh by driving the installed console script exactly the way a shell does when
the user presses <TAB> — no interactive shell, no network, no keyring.
"""
from __future__ import annotations

import os
import shutil
import subprocess

import pytest

pytestmark = pytest.mark.skipif(
    shutil.which("osinator") is None, reason="osinator not on PATH"
)


def _run_completion(env_extra: dict) -> subprocess.CompletedProcess:
    """Invoke the installed `osinator` with a completion instruction set."""
    exe = shutil.which("osinator")
    env = {**os.environ, **env_extra}
    return subprocess.run([exe], capture_output=True, text=True, env=env, check=False)


def test_completion_bash_emits_subcommands():
    # bash drives completion via COMP_WORDS / COMP_CWORD.
    result = _run_completion(
        {
            "_OSINATOR_COMPLETE": "complete_bash",
            "COMP_WORDS": "osinator case ",
            "COMP_CWORD": "2",
        }
    )
    assert result.returncode == 0
    for sub in ("new", "list", "search", "report"):
        assert sub in result.stdout


def test_completion_zsh_emits_arguments():
    # zsh drives completion via _TYPER_COMPLETE_ARGS and expects _arguments.
    result = _run_completion(
        {
            "_OSINATOR_COMPLETE": "complete_zsh",
            "_TYPER_COMPLETE_ARGS": "osinator case ",
        }
    )
    assert result.returncode == 0
    assert "_arguments" in result.stdout
    assert "new" in result.stdout