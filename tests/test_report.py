"""Local tests for report rendering (Markdown / HTML / PDF)."""
from __future__ import annotations

import pytest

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


def test_render_html_contains_core_fields():
    case = case_mod.new_case("Acme investigation", "acme.com", "tester")
    case = case_mod.append_evidence(
        case, source="dns", query="acme.com", data={"Status": 0}
    )
    case["entities"] = [{"type": "domain", "value": "acme.com", "notes": ""}]
    html = report.render_html(case)
    assert "<!DOCTYPE html>" in html
    assert "Acme investigation" in html
    assert "acme.com" in html
    assert "tester" in html
    assert "dns" in html
    assert "<table>" in html
    assert "<pre>" in html


def test_render_html_is_self_contained():
    case = case_mod.new_case("T", "example.com", "tester")
    html = report.render_html(case)
    # No external assets — the document must render offline.
    assert "http://" not in html
    assert "https://" not in html
    assert "<link" not in html
    assert "<script" not in html


def test_render_html_empty_case_is_valid():
    case = case_mod.new_case("Empty", "example.com", "tester")
    html = report.render_html(case)
    assert "Empty" in html
    assert "none recorded" in html
    assert "no evidence recorded" in html


def test_render_html_escapes_case_content():
    case = case_mod.new_case("<script>alert(1)</script>", "example.com", "tester")
    html = report.render_html(case)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_render_pdf_requires_weasyprint():
    try:
        import weasyprint  # noqa: F401
    except ImportError:
        pass
    else:
        pytest.skip("weasyprint installed — error path not exercised")
    with pytest.raises(RuntimeError, match="weasyprint"):
        report.render_pdf(case_mod.new_case("T", "example.com", "tester"))
