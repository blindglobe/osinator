"""Tests for entity normalization and dedup (osinator.normalize)."""
from __future__ import annotations

import pytest

from osinator import normalize as normalize_mod


def test_normalize_email_lowercased_and_trimmed():
    assert normalize_mod.normalize_email("  Alice@Example.COM ") == "alice@example.com"


def test_normalize_domain_rules():
    assert normalize_mod.normalize_domain("Example.COM.") == "example.com"
    assert normalize_mod.normalize_domain("www.Example.com") == "example.com"
    assert normalize_mod.normalize_domain("*.Example.com") == "example.com"
    assert normalize_mod.normalize_domain("sub.example.com") == "sub.example.com"


def test_normalize_url_rules():
    assert normalize_mod.normalize_url("HTTPS://Example.COM/path") == "https://example.com/path"
    assert normalize_mod.normalize_url("https://example.com/path/") == "https://example.com/path/"  # non-empty trailing slash kept
    assert normalize_mod.normalize_url("https://example.com/") == "https://example.com"
    assert normalize_mod.normalize_url("http://example.com:80/a") == "http://example.com/a"
    assert normalize_mod.normalize_url("https://example.com:443/a") == "https://example.com/a"
    assert normalize_mod.normalize_url("https://example.com/a?b=2&c=1#frag") == "https://example.com/a?b=2&c=1"
    assert normalize_mod.normalize_url("https://example.com:8443/a") == "https://example.com:8443/a"


def test_normalize_ip_canonical():
    assert normalize_mod.normalize_ip("8.8.8.8") == "8.8.8.8"
    assert normalize_mod.normalize_ip("2001:0db8:0000:0000:0000:0000:0000:0001") == "2001:db8::1"
    with pytest.raises(ValueError):
        normalize_mod.normalize_ip("999.1.1.1")


def test_normalize_entity_dispatch_and_unknown_type():
    assert normalize_mod.normalize_entity("domains", "WWW.Example.com.") == ("domain", "example.com")
    with pytest.raises(ValueError, match="unknown entity type"):
        normalize_mod.normalize_entity("phones", "123")


def test_dedup_merges_variants_and_provenance():
    candidates = [
        {"type": "domain", "value": "example.com", "raw": "www.example.com",
         "source": "dns", "query": "example.com", "fetched_at": "2026-01-01T00:00:00+00:00"},
        {"type": "domain", "value": "example.com", "raw": "example.com",
         "source": "rdap", "query": "example.com", "fetched_at": "2026-01-02T00:00:00+00:00"},
    ]
    merged = normalize_mod.dedup_entities(candidates)
    assert len(merged) == 1
    e = merged[0]
    assert e["value"] == "example.com"
    assert e["variants"] == ["example.com", "www.example.com"]
    assert {p["source"] for p in e["provenance"]} == {"dns", "rdap"}


def test_dedup_distinct_values_stay_separate():
    candidates = [
        {"type": "domain", "value": "a.com", "raw": "a.com", "source": "dns", "query": "a.com", "fetched_at": "t"},
        {"type": "domain", "value": "b.com", "raw": "b.com", "source": "dns", "query": "b.com", "fetched_at": "t"},
    ]
    assert len(normalize_mod.dedup_entities(candidates)) == 2


def test_entities_for_case_collects_from_evidence():
    case = {
        "evidence": [
            {
                "source": "subdomains",
                "query": "example.com",
                "fetched_at": "2026-01-01T00:00:00+00:00",
                "data": {"query": "example.com", "subdomains": ["www.example.com", "api.example.com"], "count": 2},
            }
        ]
    }
    entities = normalize_mod.entities_for_case(case)
    values = {e["value"] for e in entities}
    assert "example.com" in values
    assert "api.example.com" in values
    # www.example.com normalizes to example.com — merged with the query entity
    example = next(e for e in entities if e["value"] == "example.com")
    assert "www.example.com" in example["variants"]
    assert example["provenance"][0]["source"] == "subdomains"


def test_entities_for_case_empty():
    assert normalize_mod.entities_for_case({"evidence": []}) == []
