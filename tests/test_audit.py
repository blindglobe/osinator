"""Local tests for the audit log (append + per-case extraction)."""
from __future__ import annotations

from osinator import audit


def test_log_appends_jsonl(tmp_path):
    p = tmp_path / "audit.jsonl"
    audit.log(p, action="query", source="dns", query="example.com")
    audit.log(p, action="query-ok", source="dns", query="example.com", detail="case=abc123")
    lines = p.read_text().strip().splitlines()
    assert len(lines) == 2
    import json

    entries = [json.loads(line) for line in lines]
    assert entries[0]["action"] == "query"
    assert entries[1]["detail"] == "case=abc123"


def test_entries_for_case_filters(tmp_path):
    p = tmp_path / "audit.jsonl"
    audit.log(p, action="query", source="dns", query="a.com", detail="case=aaaa1111")
    audit.log(p, action="query", source="dns", query="b.com", detail="case=bbbb2222")
    audit.log(p, action="query-error", source="dns", query="a.com", detail="case=aaaa1111 | boom")
    audit.log(p, action="query", source="dns", query="c.com", detail="")

    entries = audit.entries_for_case(p, "aaaa1111")
    assert len(entries) == 2
    assert {e["action"] for e in entries} == {"query", "query-error"}


def test_entries_for_case_missing_log(tmp_path):
    assert audit.entries_for_case(tmp_path / "nope.jsonl", "aaaa1111") == []


def test_entries_for_case_skips_malformed_lines(tmp_path):
    p = tmp_path / "audit.jsonl"
    p.write_text('{"action": "query", "detail": "case=aaaa1111"}\nnot json\n\n')
    entries = audit.entries_for_case(p, "aaaa1111")
    assert len(entries) == 1