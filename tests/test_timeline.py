"""Tests for the timeline view (osinator.timeline)."""
from __future__ import annotations

import json

from typer.testing import CliRunner

from osinator import timeline as timeline_mod

runner = CliRunner()


def test_timeline_sorts_ascending_by_instant():
    case = {
        "evidence": [
            {"source": "dns", "query": "b.com", "fetched_at": "2026-01-02T00:00:00+00:00", "data": {}},
            {"source": "dns", "query": "a.com", "fetched_at": "2026-01-01T05:00:00+02:00", "data": {}},
            {"source": "dns", "query": "c.com", "fetched_at": "2026-01-01T04:00:00+00:00", "data": {}},
        ]
    }
    entries = timeline_mod.timeline_for_case(case)
    # 2026-01-01T05:00:00+02:00 == 03:00 UTC — before 04:00 UTC
    assert [e["query"] for e in entries] == ["a.com", "c.com", "b.com"]
    assert [e["index"] for e in entries] == [1, 2, 0]


def test_timeline_unparseable_timestamps_go_last_in_original_order():
    case = {
        "evidence": [
            {"source": "dns", "query": "bad-1", "fetched_at": "not-a-date", "data": {}},
            {"source": "dns", "query": "good", "fetched_at": "2026-01-01T00:00:00+00:00", "data": {}},
            {"source": "dns", "query": "bad-2", "fetched_at": "", "data": {}},
        ]
    }
    entries = timeline_mod.timeline_for_case(case)
    assert [e["query"] for e in entries] == ["good", "bad-1", "bad-2"]


def test_timeline_naive_timestamp_treated_as_utc():
    case = {
        "evidence": [
            {"source": "dns", "query": "naive", "fetched_at": "2026-01-01T00:00:00", "data": {}},
            {"source": "dns", "query": "aware", "fetched_at": "2026-01-01T00:00:00+01:00", "data": {}},
        ]
    }
    entries = timeline_mod.timeline_for_case(case)
    # naive == 00:00 UTC; aware 01:00 offset == 23:00 UTC previous day — aware first
    assert [e["query"] for e in entries] == ["aware", "naive"]


def test_timeline_empty():
    assert timeline_mod.timeline_for_case({"evidence": []}) == []
    assert timeline_mod.timeline_for_case({}) == []


def test_timeline_preserves_evidence_index_and_fields():
    case = {
        "evidence": [
            {"source": "github", "query": "acme", "fetched_at": "2026-01-01T00:00:00+00:00",
             "data": {"repos": ["acme/api"]}},
        ]
    }
    (entry,) = timeline_mod.timeline_for_case(case)
    assert entry == {
        "index": 0,
        "source": "github",
        "query": "acme",
        "fetched_at": "2026-01-01T00:00:00+00:00",
    }


def test_cli_timeline_table_and_json(tmp_path):
    from osinator import case as case_mod
    from osinator import config as config_mod
    from osinator.cli import app

    cfg = tmp_path / "config.toml"
    cfg.write_text(
        f'cases_repo = "{tmp_path}/cases"\n'
        f'audit_log = "{tmp_path}/audit.jsonl"\n'
        "[ethics]\n"
        "enabled = true\n"
        "[ethics.sources]\n"
        "dns = true\n"
    )
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["case", "new", "--title", "T", "--target", "example.com"], env=env)
    assert result.exit_code == 0
    case_id = result.output.split("Created case")[1].split()[0].strip()

    cfg_obj = config_mod.load(cfg)
    case = case_mod.load_case(case_id, cfg_obj.cases_repo)
    case_mod.append_evidence(case, source="dns", query="b.com", data={"query": "b.com"})
    case_mod.append_evidence(case, source="dns", query="a.com", data={"query": "a.com"})
    # append_evidence uses now_iso() — force distinct timestamps for a stable order
    case["evidence"][0]["fetched_at"] = "2026-01-02T00:00:00+00:00"
    case["evidence"][1]["fetched_at"] = "2026-01-01T00:00:00+00:00"
    case_mod.save_case(case, cfg_obj.cases_repo)

    result = runner.invoke(app, ["case", "timeline", case_id], env=env)
    assert result.exit_code == 0
    assert "a.com" in result.output
    assert "b.com" in result.output
    assert result.output.index("a.com") < result.output.index("b.com")

    result = runner.invoke(app, ["case", "timeline", case_id, "--json"], env=env)
    assert result.exit_code == 0
    entries = json.loads(result.output)
    assert [e["query"] for e in entries] == ["a.com", "b.com"]


def test_cli_timeline_empty(tmp_path):
    from osinator import case as case_mod
    from osinator import config as config_mod
    from osinator.cli import app

    cfg = tmp_path / "config.toml"
    cfg.write_text(
        f'cases_repo = "{tmp_path}/cases"\n'
        f'audit_log = "{tmp_path}/audit.jsonl"\n'
        "[ethics]\n"
        "enabled = true\n"
        "[ethics.sources]\n"
        "dns = true\n"
    )
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["case", "new", "--title", "T", "--target", "example.com"], env=env)
    assert result.exit_code == 0
    case_id = result.output.split("Created case")[1].split()[0].strip()

    result = runner.invoke(app, ["case", "timeline", case_id], env=env)
    assert result.exit_code == 0
    assert "No evidence recorded" in result.output
