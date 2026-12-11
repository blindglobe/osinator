"""Example adapter: passive DNS via the public DNS-over-HTTPS endpoint.

No API key, no scraping, no stealth — a single read-only public query.
"""
from __future__ import annotations

from .base import BaseAdapter


class DnsAdapter(BaseAdapter):
    name = "dns"
    category = "passive-dns"

    def fetch(self, query: str) -> dict:
        resp = self.client.get(
            "https://dns.google/resolve",
            params={"name": query, "type": "A"},
        )
        resp.raise_for_status()
        return resp.json()
