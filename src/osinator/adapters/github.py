"""GitHub adapter — public repository search (no auth at low volume).

Uses the public search API (https://api.github.com/search/repositories).
Unauthenticated requests are rate-limited (10 req/min), so this adapter uses a
longer timeout. Note: this searches repositories, not code — code search
requires an authenticated token.
"""
from __future__ import annotations

from .base import BaseAdapter


class GithubAdapter(BaseAdapter):
    name = "github"
    category = "passive-github"
    timeout = 60.0

    def fetch(self, query: str) -> dict:
        query = query.strip()
        if not query:
            raise ValueError("github requires a non-empty search query")

        resp = self.client.get(
            "https://api.github.com/search/repositories",
            params={"q": query, "per_page": 10},
            headers={"Accept": "application/vnd.github+json"},
        )
        resp.raise_for_status()
        data = resp.json()

        return {
            "query": query,
            "type": "repository",
            "total_count": data.get("total_count", 0),
            "incomplete_results": data.get("incomplete_results", False),
            "items": [
                {
                    "full_name": item.get("full_name"),
                    "description": item.get("description"),
                    "stargazers_count": item.get("stargazers_count"),
                    "forks_count": item.get("forks_count"),
                    "open_issues_count": item.get("open_issues_count"),
                    "language": item.get("language"),
                    "html_url": item.get("html_url"),
                    "created_at": item.get("created_at"),
                    "updated_at": item.get("updated_at"),
                }
                for item in (data.get("items") or [])
            ],
        }
