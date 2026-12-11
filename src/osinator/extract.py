"""Entity extraction from free text.

Pure and local (unless --file points at an http(s) URL). Regex-based
heuristic — results are candidates for human review, not ground truth.

Known limitations:
- A URL containing a nested URL (e.g. a redirect query param) is matched as
  a single URL.
- Domain-like tokens such as "report.pdf" are matched as domains — the
  heuristic cannot distinguish a domain from a filename.
- IPv4-mapped/prefixed IPv6 tokens are masked first so IPv4 is not double-counted.
"""
from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from urllib.parse import urlparse

import httpx

from . import audit

_URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\b")
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_TOKEN_RE = re.compile(r"[A-Za-z0-9.:_-]+")
_DOMAIN_RE = re.compile(r"\b(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}\b")
_TRAILING_PUNCT = ".,;:!?)]}>\"'"


def _strip_trailing_punct(s: str) -> str:
    return s.rstrip(_TRAILING_PUNCT)


def _extract_urls(text: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for m in _URL_RE.finditer(text):
        url = _strip_trailing_punct(m.group(0))
        if url and url not in seen:
            seen.add(url)
            out.append(url)
    return sorted(out)


def _extract_emails(text: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for m in _EMAIL_RE.finditer(text):
        email = m.group(0).lower()
        if email not in seen:
            seen.add(email)
            out.append(email)
    return sorted(out)


def _extract_ips(text: str) -> list[str]:
    # IPv6 first — mask validated IPv6 tokens so an IPv4 embedded in an IPv6
    # address is not double-counted as a separate IPv4 entity.
    masked = text
    ips: list[str] = []
    seen: set[str] = set()
    for token in _TOKEN_RE.findall(text):
        if ":" not in token:
            continue
        try:
            addr = ipaddress.ip_address(token)
        except ValueError:
            continue
        if not isinstance(addr, ipaddress.IPv6Address):
            continue
        if token not in seen:
            seen.add(token)
            ips.append(token)
            masked = masked.replace(token, " ", 1)
    for m in _IPV4_RE.finditer(masked):
        token = m.group(0)
        try:
            ipaddress.ip_address(token)
        except ValueError:
            continue
        if token not in seen:
            seen.add(token)
            ips.append(token)
    return sorted(ips)


def _extract_domains(text: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for m in _DOMAIN_RE.finditer(text):
        domain = m.group(0).lower()
        if domain not in seen:
            seen.add(domain)
            out.append(domain)
    return sorted(out)


def extract_entities(text: str) -> dict:
    """Extract emails, domains, URLs, and IPs from free text.

    Returns a dict with keys "emails", "domains", "urls", "ips" — each a
    sorted, deduplicated list. Domains are extracted from the full text,
    including domains embedded in emails and URLs (they are reported as
    separate entity types).
    """
    text = text or ""
    return {
        "emails": _extract_emails(text),
        "domains": _extract_domains(text),
        "urls": _extract_urls(text),
        "ips": _extract_ips(text),
    }


def fetch_url(url: str, *, client: httpx.Client | None = None, timeout: float = 30.0) -> str:
    """Fetch a URL and return its text content."""
    owns_client = client is None
    client = client or httpx.Client(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": "osinator/0.1 (single-person OSINT CLI)"},
    )
    try:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.text
    finally:
        if owns_client:
            client.close()


def read_source(spec: str, *, audit_log, client: httpx.Client | None = None) -> str:
    """Read text from a plain path, a file:// URL, or an http(s):// URL.

    Plain paths and file:// URLs are local reads (no audit entry). http(s)://
    URLs are outbound fetches — logged to the audit log (query/query-ok/
    query-error), same discipline as adapters.
    """
    if "://" in spec:
        parsed = urlparse(spec)
        scheme = parsed.scheme.lower()
        if scheme == "file":
            if parsed.netloc and parsed.netloc != "localhost":
                raise ValueError(f"remote file:// URLs are not supported: {spec}")
            return Path(parsed.path).expanduser().read_text()
        if scheme in ("http", "https"):
            audit.log(audit_log, action="query", source="extract", query=spec, detail="fetch")
            try:
                text = fetch_url(spec, client=client)
            except Exception as exc:
                audit.log(audit_log, action="query-error", source="extract", query=spec, detail=str(exc))
                raise
            audit.log(audit_log, action="query-ok", source="extract", query=spec, detail="fetch")
            return text
        raise ValueError(
            f"unsupported scheme in --file: {scheme!r} — expected a plain path, file://, http://, or https:// URL"
        )
    return Path(spec).expanduser().read_text()
