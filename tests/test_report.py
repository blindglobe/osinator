"""Local tests for report rendering (Markdown / HTML / PDF / CSV)."""
from __future__ import annotations

import csv
import io
import json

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


def _sample_case():
    case = case_mod.new_case("Acme investigation", "acme.com", "tester")
    case["entities"] = [{"type": "domain", "value": "acme.com", "notes": "primary target"}]
    case = case_mod.append_evidence(case, source="dns", query="acme.com", data={"Status": 0})
    return case


def test_render_csv_entities_and_evidence():
    rows = list(csv.reader(io.StringIO(report.render_csv(_sample_case()))))
    assert rows[0] == ["record_type", "source", "query", "fetched_at", "type", "value", "notes", "data"]
    entity_rows = [r for r in rows[1:] if r[0] == "entity"]
    evidence_rows = [r for r in rows[1:] if r[0] == "evidence"]
    assert len(entity_rows) == 1
    assert entity_rows[0][4:7] == ["domain", "acme.com", "primary target"]
    assert len(evidence_rows) == 1
    assert evidence_rows[0][1:3] == ["dns", "acme.com"]
    assert evidence_rows[0][3]  # fetched_at present
    assert json.loads(evidence_rows[0][7]) == {"Status": 0}


def test_render_csv_empty_case_has_header_only():
    rows = list(csv.reader(io.StringIO(report.render_csv(case_mod.new_case("T", "example.com", "tester")))))
    assert len(rows) == 1


def test_render_csv_quotes_special_chars():
    case = case_mod.new_case("T", "example.com", "tester")
    case["entities"] = [{"type": "note", "value": 'has, commas and "quotes"', "notes": ""}]
    rows = list(csv.reader(io.StringIO(report.render_csv(case))))
    assert rows[1][5] == 'has, commas and "quotes"'


def test_render_custom_template(tmp_path):
    tpl = tmp_path / "custom.md.j2"
    tpl.write_text("# CUSTOM: {{ case.title }} — {{ case.target }}\n{% for e in case.entities %}- {{ e.value }}\n{% endfor %}")
    case = _sample_case()
    md = report.render(case, template=tpl)
    assert "# CUSTOM: Acme investigation — acme.com" in md
    assert "- acme.com" in md
    # block tags on their own lines are trimmed
    assert "\n\n" not in md.strip()


def test_render_custom_template_default_unchanged(tmp_path):
    case = _sample_case()
    assert report.render(case) == report.TEMPLATE.render(case=case)


def test_render_missing_template_raises(tmp_path):
    with pytest.raises(FileNotFoundError, match="no such report template"):
        report.render(_sample_case(), template=tmp_path / "nope.j2")
