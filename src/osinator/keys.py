"""API key storage via the OS keyring.

Keys never touch the repo or the config file — only the OS keyring (service
name "osinator") and, optionally, an env var named in the config. The keyring
is injectable for tests.
"""
from __future__ import annotations

import keyring
from keyring.errors import PasswordDeleteError

SERVICE = "osinator"


def set_key(name: str, value: str) -> None:
    keyring.set_password(SERVICE, name, value)


def get_key(name: str) -> str | None:
    return keyring.get_password(SERVICE, name)


def delete_key(name: str) -> bool:
    """Delete a key. Returns True if something was deleted, False if not present."""
    try:
        keyring.delete_password(SERVICE, name)
        return True
    except PasswordDeleteError:
        return False
