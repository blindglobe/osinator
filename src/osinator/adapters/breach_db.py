"""Breach database adapter — HaveIBeenPwned breached-account check.

Requires an API key (configured via `osinator config set-key hibp`, an env var
named in the config, or the keyring). Read-only; no scraping.
"""
from __future__ import annotations

from urllib.parse import quote

from .base import BaseAdapter


class BreachDbAdapter(BaseAdapter):
    name = "breach-db"
    category = "breach-db"

    def fetch(self, query: str) -> dict:
        api_key = self.config.api_key("hibp")
        if not api_key:
            raise RuntimeError(
                "breach-db requires an API key — run `osinator config set-key hibp` "
                '(or set [api_keys] hibp = "HIBP_API_KEY" in the config)'
            )
        resp = self.client.get(
            f"https://haveibeenpwned.com/api/v3/breachedaccount/{quote(query, safe='')}",
            params={"truncateResponse": "false"},
            headers={"hibp-api-key": api_key},
        )
        if resp.status_code == 404:
            return {"account": query, "breached": False, "breaches": []}
        resp.raise_for_status()
        breaches = resp.json()
        return {
            "account": query,
            "breached": True,
            "breaches": [
                {
                    "name": b.get("Name"),
                    "domain": b.get("Domain"),
                    "breachDate": b.get("BreachDate"),
                    "pwnCount": b.get("PwnCount"),
                    "dataClasses": b.get("DataClasses"),
                }
                for b in breaches
            ],
        }
