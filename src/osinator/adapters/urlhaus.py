"""URLhaus adapter — malicious-URL lookup (abuse.ch).

Free with a free Auth-Key (registration at abuse.ch). Read-only. The key is
configured via `osinator config set-key urlhaus` or an env var named in the
config — never stored in the repo or the config file.
"""
from __future__ import annotations

from .base import BaseAdapter


class UrlhausAdapter(BaseAdapter):
    name = "urlhaus"
    category = "threat-intel"

    def fetch(self, query: str) -> dict:
        query = query.strip()
        if not query.lower().startswith(("http://", "https://")):
            raise ValueError(f"urlhaus requires a URL (http/https), got: {query!r}")

        api_key = self.config.api_key("urlhaus")
        if not api_key:
            raise RuntimeError(
                "urlhaus requires an API key — run `osinator config set-key urlhaus` "
                '(or set [api_keys] urlhaus = "URLHAUS_AUTH_KEY" in the config)'
            )

        resp = self.client.post(
            "https://urlhaus-api.abuse.ch/v1/url/",
            data={"url": query},
            headers={"Auth-Key": api_key},
        )
        resp.raise_for_status()
        data = resp.json()

        status = data.get("query_status")
        if status == "invalid_url":
            raise ValueError(f"urlhaus rejected the URL as invalid: {query!r}")

        return {
            "query": query,
            "type": "url",
            "status": status,
            "id": data.get("id"),
            "urlhaus_reference": data.get("urlhaus_reference"),
            "url_status": data.get("url_status"),
            "host": data.get("host"),
            "date_added": data.get("date_added"),
            "last_online": data.get("last_online"),
            "threat": data.get("threat"),
            "blacklists": data.get("blacklists"),
            "tags": data.get("tags"),
        }
