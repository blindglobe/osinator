"""Entity normalization and dedup of evidence.

Pure and local. Derived from a case's evidence — nothing is stored back into
the case file. Same entity appearing across sources is merged into one entity
with full provenance (which source/query contributed it).

Normalization rules (applied per entity type):

- emails: trimmed, lowercased.
- domains: trimmed, lowercased, trailing dot stripped, leading "*." wildcard
  prefix stripped, leading "www." stripped.
- urls: scheme and host lowercased, default ports (80 for http, 443 for
  https) dropped, fragment dropped, trailing slash on an empty path dropped.
  Path and query are preserved as-is — they are not normalized (query param
  order and encoding are left untouched).
- ips: canonical form via ipaddress (IPv6 compressed, IPv4 as dotted quad).

Known limitations:
- Domains are not punycode-normalized beyond lowercase; an IDN is kept as
  entered (as long as it is a valid string).
- URL normalization does not sort query params, decode percent-encoding, or
  resolve dot-segments — those remain as extracted.
"""
from __future__ import annotations

import ipaddress
import json
from urllib.parse import urlsplit, urlunsplit

from . import extract as extract_mod

_DEFAULT_PORTS = {"http": 80, "https": 443}


def normalize_email(value: str) -> str:
    v = (value or "").strip().lower()
    if not v:
        raise ValueError("empty email")
    return v


def normalize_domain(value: str) -> str:
    v = (value or "").strip().lower().rstrip(".")
    if not v:
        raise ValueError("empty domain")
    if v.startswith("*."):
        v = v[2:]
    if v.startswith("www."):
        v = v[4:]
    if not v:
        raise ValueError("empty domain")
    return v


def normalize_url(value: str) -> str:
    v = (value or "").strip()
    if not v:
        raise ValueError("empty url")
    parts = urlsplit(v)
    if not parts.scheme or not parts.netloc:
        raise ValueError(f"not a URL: {value!r}")
    scheme = parts.scheme.lower()
    host = parts.hostname.lower() if parts.hostname else ""
    if not host:
        raise ValueError(f"not a URL: {value!r}")
    port = parts.port
    if port is not None and port == _DEFAULT_PORTS.get(scheme):
        port = None
    netloc = host if port is None else f"{host}:{port}"
    path = parts.path
    if path == "/":
        path = ""
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def normalize_ip(value: str) -> str:
    v = (value or "").strip()
    if not v:
        raise ValueError("empty ip")
    return str(ipaddress.ip_address(v))


_NORMALIZERS = {
    "email": normalize_email,
    "emails": normalize_email,
    "domain": normalize_domain,
    "domains": normalize_domain,
    "url": normalize_url,
    "urls": normalize_url,
    "ip": normalize_ip,
    "ips": normalize_ip,
}

_TYPE_ALIASES = {
    "email": "email", "emails": "email",
    "domain": "domain", "domains": "domain",
    "url": "url", "urls": "url",
    "ip": "ip", "ips": "ip",
}


def merge_key(entity_type: str, value: str) -> tuple[str, str]:
    """Canonical merge key for an entity: (type, normalized value).

    Deliberately narrow: provenance is a set of distinct records (one per
    source/query/fetched_at/evidence_index/extraction), and distinct-source
    corroboration is computed from the provenance list — never stored — so
    the merge key never has to change when confidence scoring (#8) lands.
    """
    return (entity_type, value)


def normalize_entity(entity_type: str, value: str) -> tuple[str, str]:
    """Normalize one entity. Returns (canonical type, normalized value)."""
    key = (entity_type or "").strip().lower()
    canon = _TYPE_ALIASES.get(key)
    if canon is None:
        raise ValueError(f"unknown entity type: {entity_type!r}")
    return canon, _NORMALIZERS[key](value)


def collect_candidates(case: dict) -> list[dict]:
    """Extract raw entity candidates from a case's evidence.

    Each candidate: {type, value, raw, source, query, fetched_at,
    evidence_index, extraction}. The query is included as text because it is
    itself often an entity (e.g. a domain query). Query text and evidence
    data are extracted separately so a candidate can record which one
    produced it (extraction: "query" | "data"). Evidence data is dumped to
    JSON for the extractor — a generic, adapter-agnostic approach; extraction
    is a candidate heuristic.
    """
    candidates: list[dict] = []
    for index, ev in enumerate(case.get("evidence", [])):
        query = ev.get("query", "")
        data_text = json.dumps(ev.get("data", {}), sort_keys=True)
        for extraction, text in (("query", query), ("data", data_text)):
            extracted = extract_mod.extract_entities(text)
            for entity_type, key in (("email", "emails"), ("domain", "domains"), ("url", "urls"), ("ip", "ips")):
                for raw in extracted[key]:
                    try:
                        canon, value = normalize_entity(entity_type, raw)
                    except ValueError:
                        continue
                    candidates.append(
                        {
                            "type": canon,
                            "value": value,
                            "raw": raw,
                            "source": ev.get("source", ""),
                            "query": query,
                            "fetched_at": ev.get("fetched_at", ""),
                            "evidence_index": index,
                            "extraction": extraction,
                        }
                    )
    return candidates


def dedup_entities(candidates: list[dict]) -> list[dict]:
    """Merge candidates into one entity per (type, normalized value).

    Each merged entity: {type, value, variants (sorted raw values seen),
    provenance (list of {source, query, fetched_at, evidence_index,
    extraction}, deduplicated)}. Provenance records are kept per distinct
    evidence item and extraction context — two evidence items with the same
    source/query/fetched_at never collapse into one record.
    """
    merged: dict[tuple[str, str], dict] = {}
    for c in candidates:
        key = merge_key(c["type"], c["value"])
        entry = merged.get(key)
        if entry is None:
            entry = {"type": c["type"], "value": c["value"], "variants": set(), "provenance": [], "_prov_keys": set()}
            merged[key] = entry
        entry["variants"].add(c["raw"])
        prov = {
            "source": c.get("source", ""),
            "query": c.get("query", ""),
            "fetched_at": c.get("fetched_at", ""),
            "evidence_index": c.get("evidence_index"),
            "extraction": c.get("extraction", "data"),
        }
        prov_key = (prov["source"], prov["query"], prov["fetched_at"], prov["evidence_index"], prov["extraction"])
        if prov_key not in entry["_prov_keys"]:
            entry["_prov_keys"].add(prov_key)
            entry["provenance"].append(prov)
    out = []
    for entry in merged.values():
        out.append(
            {
                "type": entry["type"],
                "value": entry["value"],
                "variants": sorted(entry["variants"]),
                "provenance": sorted(
                    entry["provenance"],
                    key=lambda p: (p["source"], p["query"], p["fetched_at"], str(p["evidence_index"]), p["extraction"]),
                ),
            }
        )
    out.sort(key=lambda e: (e["type"], e["value"]))
    return out


def entities_for_case(case: dict) -> list[dict]:
    """Normalize and dedup all entities in a case's evidence."""
    return dedup_entities(collect_candidates(case))
