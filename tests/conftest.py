"""Shared fixtures.

Local tests (no network) use fakes and temp dirs. Internet-marked tests are
deselected by default — run with `uv run pytest -m internet`.
"""
from __future__ import annotations

import keyring
import pytest

from osinator import keys


@pytest.fixture
def fake_keyring(monkeypatch):
    """In-memory keyring stub injected into osinator.keys."""

    class FakeKeyring:
        def __init__(self):
            self.store: dict[tuple[str, str], str] = {}

        def set_password(self, service, name, value):
            self.store[(service, name)] = value

        def get_password(self, service, name):
            return self.store.get((service, name))

        def delete_password(self, service, name):
            if (service, name) not in self.store:
                raise keyring.errors.PasswordDeleteError("not found")
            del self.store[(service, name)]

    fake = FakeKeyring()
    monkeypatch.setattr(keys, "keyring", fake)
    return fake


@pytest.fixture
def tmp_config(tmp_path):
    """A temp config file with a temp cases repo and audit log."""

    def _make(**overrides):
        repo = overrides.get("cases_repo", tmp_path / "cases")
        audit = overrides.get("audit_log", tmp_path / "audit.jsonl")
        sources = overrides.get("sources", {"dns": True, "breach-db": True})
        src_lines = "\n".join(f"{name} = {str(v).lower()}" for name, v in sources.items())
        cfg = tmp_path / "config.toml"
        cfg.write_text(
            f'cases_repo = "{repo}"\n'
            f'audit_log = "{audit}"\n'
            "[ethics]\n"
            "enabled = true\n"
            "[ethics.sources]\n"
            f"{src_lines}\n"
        )
        return cfg

    return _make


@pytest.fixture
def git_cases_repo(tmp_path):
    """A git-initialized cases repo in /tmp, cleaned up after the test.

    Yields the repo Path. Use it for examples, illustrations, and anything
    that needs a real (throwaway) cases repo — never a persistent one.
    """
    import shutil
    import subprocess

    repo = tmp_path / "cases"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "commit", "-q", "--allow-empty", "-m", "init"],
        cwd=repo, check=True,
    )
    yield repo
    shutil.rmtree(repo, ignore_errors=True)
