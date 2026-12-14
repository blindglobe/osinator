"""Tests for graph export (osinator.graph)."""
from __future__ import annotations

import json

from typer.testing import CliRunner

from osinator import graph as graph_mod

runner = CliRunner()


def _case():
    return {
        "id": "abc123",
        "title": "T",
        "target": "example.com",
        "owner": "me",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
        "entities": [],
        "evidence": [
            {
                "source": "subdomains",
                "query": "example.com",
                "fetched_at": "2026-01-01T00:00:00+00:00",
                "data": {"query": "example.com", "subdomains": ["www.example.com", "api.example.com"]},
            },
            {
                "source": "github",
                "query": "api.example.com",
                "fetched_at": "2026-01-02T00:00:00+00:00",
                "data": {"query": "api.example.com", "repos": ["acme/api.example.com"]},
            },
        ],
    }


def test_graph_builds_nodes_and_edges():
    graph = graph_mod.graph_for_case(_case())
    assert graph["version"] == 1
    assert graph["case_id"] == "abc123"

    kinds = {n["kind"] for n in graph["nodes"]}
    assert kinds == {"entity", "evidence", "source"}

    entity_nodes = [n for n in graph["nodes"] if n["kind"] == "entity"]
    assert {n["label"] for n in entity_nodes} == {"example.com", "api.example.com"}

    evidence_nodes = [n for n in graph["nodes"] if n["kind"] == "evidence"]
    assert [n["index"] for n in evidence_nodes] == [0, 1]

    source_nodes = [n for n in graph["nodes"] if n["kind"] == "source"]
    assert {n["label"] for n in source_nodes} == {"subdomains", "github"}

    edges = graph["edges"]
    found_in = [e for e in edges if e["kind"] == "found-in"]
    assert any(e["to"] == "evidence:0" and e["extraction"] == "data" for e in found_in)
    produced_by = [e for e in edges if e["kind"] == "produced-by"]
    assert {(e["from"], e["to"]) for e in produced_by} == {
        ("evidence:0", "source:subdomains"),
        ("evidence:1", "source:github"),
    }


def test_graph_is_deterministic():
    a = graph_mod.graph_for_case(_case())
    b = graph_mod.graph_for_case(_case())
    assert a == b


def test_graph_skips_evidence_without_source():
    case = {
        "evidence": [
            {"source": "", "query": "example.com", "fetched_at": "2026-01-01T00:00:00+00:00", "data": {}},
        ]
    }
    graph = graph_mod.graph_for_case(case)
    # the entity is still extracted from the query text, but there is no
    # evidence node and no edges (evidence with no source is skipped)
    assert [n["kind"] for n in graph["nodes"]] == ["entity"]
    assert graph["edges"] == []


def test_to_dot_renders_and_escapes():
    graph = {
        "version": 1,
        "case_id": 'we"ird',
        "nodes": [
            {"id": "entity:domain:example.com", "kind": "entity", "label": 'ex"ample.com', "entity_type": "domain"},
            {"id": "source:dns", "kind": "source", "label": "dns"},
        ],
        "edges": [
            {"from": "entity:domain:example.com", "to": "source:dns", "kind": "produced-by"},
        ],
    }
    dot = graph_mod.to_dot(graph)
    assert dot.startswith('digraph "case-we\\"ird"')
    assert 'label="ex\\"ample.com"' in dot
    assert '"entity:domain:example.com" -> "source:dns"' in dot
    assert dot.rstrip().endswith("}")


def test_cli_graph_dot_and_json(tmp_path):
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
    case_mod.append_evidence(
        case, source="subdomains", query="example.com",
        data={"query": "example.com", "subdomains": ["www.example.com"]},
    )
    case_mod.save_case(case, cfg_obj.cases_repo)

    result = runner.invoke(app, ["case", "graph", case_id], env=env)
    assert result.exit_code == 0
    assert "digraph" in result.output
    assert "example.com" in result.output

    result = runner.invoke(app, ["case", "graph", case_id, "--format", "json"], env=env)
    assert result.exit_code == 0
    doc = json.loads(result.output)
    assert doc["version"] == 1
    assert doc["case_id"] == case_id
    assert any(n["kind"] == "entity" for n in doc["nodes"])


def test_cli_graph_output_file(tmp_path):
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

    out = tmp_path / "graph.dot"
    result = runner.invoke(app, ["case", "graph", case_id, "--output", str(out)], env=env)
    assert result.exit_code == 0
    assert out.exists()
    assert "digraph" in out.read_text()


def test_cli_graph_unknown_format_errors(tmp_path):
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

    result = runner.invoke(app, ["case", "graph", case_id, "--format", "xml"], env=env)
    assert result.exit_code == 1
    assert "Unknown format" in result.output
