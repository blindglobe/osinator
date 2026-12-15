"""Local tests for Markdown report rendering."""
from __future__ import annotations

from osinator import case as case_mod
from osinator import report


def test_render_contains_core_fields():
    case = case_mod.new_case("Acme investigation", "acme.com", "tester")
    case = case_mod.append_evidence(
        case, source="dns", query="acme.com", data={"Status": 0}
    )
    md = report.render(case)
    assert "# Acme investigation" in md
    assert "acme.com" in md
    assert "tester" in md
    assert "dns" in md
    assert "acme.com" in md


def test_render_empty_case_is_valid_markdown():
    case = case_mod.new_case("Empty", "example.com", "tester")
    md = report.render(case)
    assert "# Empty" in md
    assert "_none recorded_" in md
    assert "_no evidence recorded_" in md
