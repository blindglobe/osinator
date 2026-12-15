"""Pluggable adapter base.

Every source adapter subclasses BaseAdapter and implements fetch(). The base
class enforces the ethics gate and writes the mandatory audit entry — no
adapter can bypass either, because callers only ever see run().
"""
from __future__ import annotations

from typing import Any

import httpx

from .. import audit
from ..config import Config


class EthicsViolation(RuntimeError):
    pass


class BaseAdapter:
    name: str = "base"
    category: str = "generic"
    follow_redirects: bool = False
    timeout: float = 30.0

    def __init__(self, config: Config, client: httpx.Client | None = None):
        self.config = config
        self.client = client or httpx.Client(
            timeout=self.timeout,
            follow_redirects=self.follow_redirects,
            headers={"User-Agent": "osinator/0.1 (single-person OSINT CLI)"},
        )

    def check_ethics(self) -> None:
        if not self.config.ethics.enabled:
            return
        if self.config.ethics.sources.get(self.name, False):
            return
        raise EthicsViolation(
            f"source '{self.name}' is not opted in — set "
            f"[ethics.sources] {self.name} = true in your config"
        )

    def run(self, query: str, *, case_id: str | None = None) -> dict[str, Any]:
        self.check_ethics()
        audit.log(
            self.config.audit_log,
            action="query",
            source=self.name,
            query=query,
            detail=f"case={case_id}" if case_id else "",
        )
        try:
            result = self.fetch(query)
        except Exception as exc:  # audit the failure, then re-raise
            audit.log(
                self.config.audit_log,
                action="query-error",
                source=self.name,
                query=query,
                detail=f"case={case_id} | {exc}" if case_id else str(exc),
            )
            raise
        audit.log(
            self.config.audit_log,
            action="query-ok",
            source=self.name,
            query=query,
            detail=f"case={case_id}" if case_id else "",
        )
        return result

    def fetch(self, query: str) -> dict[str, Any]:
        raise NotImplementedError
