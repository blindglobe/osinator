"""AlienVault OTX adapter — URL indicator lookup (free, read-only).

No API key required for the general indicator lookup. Rate-limited, so this
adapter uses a longer timeout.
"""
from __future__ import annotations

from urllib.parse import quote

from .base import BaseAdapter


class OtxAdapter(BaseAdapter):
    name = "otx"
    category = "threat-intel"
    timeout = 60.0

    def fetch(self, query: str) -> dict:
        query = query.strip()
        if not query.lower().startswith(("http://", "https://")):
            raise ValueError(f"otx requires a URL (http/https), got: {query!r}")

        resp = self.client.get(
            f"https://otx.alienvault.com/api/v1/indicators/url/{quote(query, safe='')}/general"
        )
        resp.raise_for_status()
        data = resp.json()

        pulse_info = data.get("pulse_info") or {}
        pulses = pulse_info.get("pulses") or []
        return {
            "query": query,
            "type": "url",
            "domain": data.get("domain"),
            "hostname": data.get("hostname"),
            "validation": [
                {
                    "name": v.get("name"),
                    "source": v.get("source"),
                    "message": v.get("message"),
                }
                for v in (data.get("validation") or [])
            ],
            "pulse_count": pulse_info.get("count", len(pulses)),
            "pulses": [
                {
                    "name": p.get("name"),
                    "tags": p.get("tags", []),
                    "modified": p.get("modified"),
                }
                for p in pulses
            ],
            "false_positive_count": len(data.get("false_positive") or []),
            "alexa": data.get("alexa"),
            "whois": data.get("whois"),
        }
