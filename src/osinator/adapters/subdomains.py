"""Subdomain enumeration adapter — certificate-transparency logs (crt.sh).

Free, read-only public CT-log search. No API key. crt.sh can be slow, so this
adapter uses a longer timeout.
"""
from __future__ import annotations

from .base import BaseAdapter


class SubdomainAdapter(BaseAdapter):
    name = "subdomains"
    category = "passive-ct"
    timeout = 60.0

    def fetch(self, query: str) -> dict:
        query = query.strip().lower().rstrip(".")
        resp = self.client.get(
            "https://crt.sh/",
            params={"q": f"%.{query}", "output": "json"},
        )
        resp.raise_for_status()
        data = resp.json()

        names: set[str] = set()
        for record in data or []:
            for raw_name in record.get("name_value", "").splitlines():
                name = raw_name.strip().lower().rstrip(".")
                if not name:
                    continue
                if name == query or name.endswith(f".{query}"):
                    names.add(name)

        return {
            "query": query,
            "type": "domain",
            "subdomains": sorted(names),
            "count": len(names),
        }
