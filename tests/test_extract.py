"""Tests for entity extraction (osinator.extract).

Golden fixtures live in tests/fixtures/extract/ — each .txt is an input and
its sibling .json is the expected extraction (verified by hand, not generated
by the code under test).
"""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from osinator import extract as extract_mod

FIXTURES = Path(__file__).parent / "fixtures" / "extract"


def _fixture_text(name):
    return (FIXTURES / name).read_text()


def _fixture_expected(name):
    return json.loads((FIXTURES / name.replace(".txt", ".json")).read_text())


def test_golden_fixtures():
    for txt in sorted(FIXTURES.glob("*.txt")):
        result = extract_mod.extract_entities(txt.read_text())
        assert result == _fixture_expected(txt.name), f"fixture mismatch: {txt.name}"


def test_empty_text():
    assert extract_mod.extract_entities("") == {"emails": [], "domains": [], "urls": [], "ips": []}


def test_url_trailing_punctuation_stripped():
    result = extract_mod.extract_entities("see https://example.com/page.")
    assert result["urls"] == ["https://example.com/page"]


def test_invalid_ipv4_dropped():
    result = extract_mod.extract_entities("bad IP 999.1.1.1 and good 8.8.8.8")
    assert result["ips"] == ["8.8.8.8"]


def test_ipv6_embedded_ipv4_not_double_counted():
    result = extract_mod.extract_entities("mapped 2001:db8::1.2.3.4 here")
    assert result["ips"] == ["2001:db8::1.2.3.4"]


def test_filename_like_token_matches_domain_heuristic():
    # Documented heuristic limitation: a filename like "report.pdf" matches the
    # domain regex (TLD "pdf" is alpha). Not filtered — extraction is a
    # candidate-generating heuristic, not ground truth.
    result = extract_mod.extract_entities("see report.pdf")
    assert "report.pdf" in result["domains"]


def test_emails_normalized_lowercase_and_deduped():
    result = extract_mod.extract_entities("Alice@Example.com and alice@example.com")
    assert result["emails"] == ["alice@example.com"]


def test_read_source_plain_path(tmp_path):
    p = tmp_path / "notes.txt"
    p.write_text("hello")
    assert extract_mod.read_source(str(p), audit_log=tmp_path / "audit.jsonl") == "hello"


def test_read_source_file_url(tmp_path):
    p = tmp_path / "notes.txt"
    p.write_text("collected from the internet")
    spec = f"file://{p}"
    assert extract_mod.read_source(spec, audit_log=tmp_path / "audit.jsonl") == "collected from the internet"


def test_read_source_http_fetches_and_audits(tmp_path):
    def handler(request):
        return httpx.Response(200, text="<html>page</html>")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    audit_log = tmp_path / "audit.jsonl"
    text = extract_mod.read_source("https://example.com/page", audit_log=audit_log, client=client)
    assert text == "<html>page</html>"
    lines = audit_log.read_text().strip().splitlines()
    assert len(lines) == 2
    assert '"action": "query"' in lines[0]
    assert '"action": "query-ok"' in lines[1]


def test_read_source_http_error_audits_and_raises(tmp_path):
    def handler(request):
        return httpx.Response(500)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    audit_log = tmp_path / "audit.jsonl"
    with pytest.raises(httpx.HTTPStatusError):
        extract_mod.read_source("https://example.com/page", audit_log=audit_log, client=client)
    lines = audit_log.read_text().strip().splitlines()
    assert any('"action": "query-error"' in line for line in lines)


def test_read_source_unsupported_scheme(tmp_path):
    with pytest.raises(ValueError, match="unsupported scheme"):
        extract_mod.read_source("sftp://example.com/x", audit_log=tmp_path / "audit.jsonl")


def test_read_source_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract_mod.read_source(str(tmp_path / "nope.txt"), audit_log=tmp_path / "audit.jsonl")
