"""Local tests for API key storage (fake keyring — no real keychain)."""
from __future__ import annotations

from osinator import keys


def test_set_get_delete(fake_keyring):
    keys.set_key("hibp", "secret")
    assert keys.get_key("hibp") == "secret"
    assert keys.delete_key("hibp") is True
    assert keys.get_key("hibp") is None


def test_delete_missing_returns_false(fake_keyring):
    assert keys.delete_key("does-not-exist") is False


def test_overwrite_existing(fake_keyring):
    keys.set_key("hibp", "old")
    keys.set_key("hibp", "new")
    assert keys.get_key("hibp") == "new"
