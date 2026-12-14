"""Tests for the provenance model storage (osinator.provenance)."""
from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from osinator import case as case_mod
from osinator import provenance as provenance_mod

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


def test_build_provenance_structured_records():
    entities = provenance_mod.build_provenance(_case())
    by_value = {e["value"]: e for e in entities}
    example = by_value["example.com"]
    # query text and data are extracted separately — distinct records
    extractions = {p["extraction"] for p in example["provenance"]}
    assert "query" in extractions
    assert "data" in extractions
    # evidence_index points back at the case's evidence list
    indices = {p["evidence_index"] for p in example["provenance"]}
    assert indices == {0}
    api = by_value["api.example.com"]
    # appears in evidence #0's data (subdomains list) and evidence #1's data
    assert {p["evidence_index"] for p in api["provenance"]} == {0, 1}


def test_distinct_evidence_items_never_collapse():
    case = {
        "evidence": [
            {"source": "dns", "query": "example.com", "fetched_at": "2026-01-01T00:00:00+00:00",
             "data": {"a": "example.com"}},
            {"source": "dns", "query": "example.com", "fetched_at": "2026-01-01T00:00:00+00:00",
             "data": {"b": "example.com"}},
        ]
    }
    entities = provenance_mod.build_provenance(case)
    example = next(e for e in entities if e["value"] == "example.com")
    # same source/query/fetched_at but different evidence items — kept distinct
    contexts = {(p["evidence_index"], p["extraction"]) for p in example["provenance"]}
    assert contexts == {(0, "query"), (0, "data"), (1, "query"), (1, "data")}


def test_cleanup_provenance_drops_invalid_and_canonicalizes():
    records = [
        {"source": "dns", "query": "example.com", "fetched_at": "2026-01-01T05:00:00+02:00",
         "evidence_index": 0, "extraction": "data"},
        {"source": "", "query": "example.com", "fetched_at": "2026-01-01T00:00:00+00:00",
         "evidence_index": 1, "extraction": "data"},
        {"source": "dns", "query": "", "fetched_at": "2026-01-01T00:00:00+00:00",
         "evidence_index": 2, "extraction": "data"},
        {"source": "dns", "query": "example.com", "fetched_at": "2026-01-01T05:00:00+02:00",
         "evidence_index": 0, "extraction": "data"},  # exact duplicate
    ]
    cleaned = provenance_mod.cleanup_provenance(records)
    assert len(cleaned) == 1
    assert cleaned[0]["fetched_at"] == "2026-01-01T03:00:00+00:00"


def test_cleanup_provenance_keeps_unparseable_timestamp():
    records = [{"source": "dns", "query": "example.com", "fetched_at": "not-a-date",
                "evidence_index": 0, "extraction": "data"}]
    cleaned = provenance_mod.cleanup_provenance(records)
    assert len(cleaned) == 1
    assert cleaned[0]["fetched_at"] == "not-a-date"


def test_save_and_load_round_trip(tmp_path):
    case = _case()
    entities = provenance_mod.build_provenance(case)
    doc = provenance_mod.build_provenance_doc(case["id"], entities)
    p = provenance_mod.save_provenance(doc, tmp_path)
    assert p.exists()
    stored = provenance_mod.load_provenance(case["id"], tmp_path)
    assert stored is not None
    assert {e["value"] for e in stored} == {e["value"] for e in entities}
    # cleanup ran on save: fetched_at canonicalized
    for e in stored:
        for rec in e["provenance"]:
            assert "+00:00" in rec["fetched_at"]


def test_load_missing_returns_none(tmp_path):
    assert provenance_mod.load_provenance("nope", tmp_path) is None


def test_load_rejects_wrong_case_id(tmp_path):
    case = _case()
    doc = provenance_mod.build_provenance_doc(case["id"], provenance_mod.build_provenance(case))
    # filename claims one case_id, content claims another — the load must refuse it
    (tmp_path / "other-id.json").write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="not 'other-id'"):
        provenance_mod.load_provenance("other-id", tmp_path)


def test_load_rejects_bad_version(tmp_path):
    p = tmp_path / "abc123.json"
    p.write_text(json.dumps({"version": 99, "case_id": "abc123", "entities": []}))
    with pytest.raises(ValueError, match="unsupported provenance version"):
        provenance_mod.load_provenance("abc123", tmp_path)


def test_save_rejects_malformed_doc(tmp_path):
    with pytest.raises(ValueError):
        provenance_mod.save_provenance({"version": 1, "case_id": "", "entities": []}, tmp_path)
    with pytest.raises(ValueError):
        provenance_mod.save_provenance({"version": 1, "case_id": "x"}, tmp_path)


def test_cli_case_provenance(tmp_path):
    from typer.testing import CliRunner

    from osinator.cli import app

    cfg = tmp_path / "config.toml"
    cfg.write_text(
        f'cases_repo = "{tmp_path}/cases"\n'
        f'audit_log = "{tmp_path}/audit.jsonl"\n'
        f'provenance_dir = "{tmp_path}/prov"\n'
        "[ethics]\n"
        "enabled = true\n"
        "[ethics.sources]\n"
        "dns = true\n"
    )
    env = {"OSINATOR_CONFIG": str(cfg)}
    result = runner.invoke(app, ["case", "new", "--title", "T", "--target", "example.com"], env=env)
    assert result.exit_code == 0
    case_id = result.output.split("Created case")[1].split()[0].strip()

    from osinator import config as config_mod

    cfg_obj = config_mod.load(cfg)
    case = case_mod.load_case(case_id, cfg_obj.cases_repo)
    case_mod.append_evidence(
        case,
        source="subdomains",
        query="example.com",
        data={"query": "example.com", "subdomains": ["www.example.com"]},
    )
    case_mod.save_case(case, cfg_obj.cases_repo)

    result = runner.invoke(app, ["case", "provenance", case_id], env=env)
    assert result.exit_code == 0
    assert "example.com" in result.output
    assert "Stored" in result.output

    result = runner.invoke(app, ["case", "provenance", case_id, "--json"], env=env)
    assert result.exit_code == 0
    doc = json.loads(result.output)
    assert doc["version"] == 1
    assert doc["case_id"] == case_id
    assert any(e["value"] == "example.com" for e in doc["entities"])


def test_merge_key_is_type_and_normalized_value():
    from osinator import normalize as normalize_mod

    assert normalize_mod.merge_key("domain", "example.com") == ("domain", "example.com")
    assert normalize_mod.merge_key("domain", "example.com") == normalize_mod.merge_key("domain", "example.com")
    assert normalize_mod.merge_key("domain", "example.com") != normalize_mod.merge_key("domain", "other.com")
    assert normalize_mod.merge_key("domain", "example.com") != normalize_mod.merge_key("ip", "example.com")


def test_structured_record_valid():
    rec = provenance_mod.structured_record(
        source="dns",
        query="example.com",
        fetched_at="2026-01-01T05:00:00+02:00",
        evidence_index=3,
        extraction="data",
    )
    assert rec == {
        "source": "dns",
        "query": "example.com",
        "fetched_at": "2026-01-01T03:00:00+00:00",
        "evidence_index": 3,
        "extraction": "data",
    }


def test_structured_record_rejects_bad_input():
    with pytest.raises(ValueError, match="source"):
        provenance_mod.structured_record(source="", query="example.com")
    with pytest.raises(ValueError, match="query"):
        provenance_mod.structured_record(source="dns", query="")
    with pytest.raises(ValueError, match="unknown extraction"):
        provenance_mod.structured_record(source="dns", query="example.com", extraction="header")
    with pytest.raises(ValueError):
        provenance_mod.structured_record(source="dns", query="example.com", evidence_index="not-an-int")


def test_structured_record_defaults_and_keeps_unparseable_timestamp():
    rec = provenance_mod.structured_record(source="dns", query="example.com", extraction="query")
    assert rec["extraction"] == "query"
    assert rec["evidence_index"] is None
    assert rec["fetched_at"] == ""
    rec = provenance_mod.structured_record(source="dns", query="example.com", fetched_at="not-a-date")
    assert rec["fetched_at"] == "not-a-date"


def test_corroboration_counts_distinct_sources():
    entity = {
        "provenance": [
            {"source": "dns", "query": "example.com", "fetched_at": "t", "evidence_index": 0, "extraction": "data"},
            {"source": "dns", "query": "example.com", "fetched_at": "t", "evidence_index": 1, "extraction": "query"},
            {"source": "rdap", "query": "example.com", "fetched_at": "t", "evidence_index": 2, "extraction": "data"},
        ]
    }
    assert provenance_mod.corroboration(entity) == 2
    assert provenance_mod.corroboration({"provenance": []}) == 0


def test_cleanup_drops_unvalidatable_records():
    records = [
        {"source": "dns", "query": "example.com", "fetched_at": "2026-01-01T00:00:00+00:00",
         "evidence_index": 0, "extraction": "bogus"},
        {"source": "dns", "query": "example.com", "fetched_at": "2026-01-01T00:00:00+00:00",
         "evidence_index": 0, "extraction": "data"},
    ]
    cleaned = provenance_mod.cleanup_provenance(records)
    assert len(cleaned) == 1
    assert cleaned[0]["extraction"] == "data"


def test_dedup_entities_merges_on_merge_key():
    from osinator import normalize as normalize_mod

    # two candidates with different raw variants merge into one entity
    candidates = [
        {"type": "domain", "value": "example.com", "raw": "www.example.com",
         "source": "dns", "query": "example.com", "fetched_at": "t"},
        {"type": "domain", "value": "example.com", "raw": "example.com",
         "source": "rdap", "query": "example.com", "fetched_at": "t"},
    ]
    merged = normalize_mod.dedup_entities(candidates)
    assert len(merged) == 1
    assert merged[0]["value"] == "example.com"
    assert provenance_mod.corroboration(merged[0]) == 2


def test_score_entity_single_high_trust_data():
    entity = {
        "provenance": [
            {"source": "rdap", "query": "example.com", "fetched_at": "t",
             "evidence_index": 0, "extraction": "data"},
        ]
    }
    sc = provenance_mod.score_entity(entity)
    assert sc["score"] == 0.9
    assert sc["band"] == "high"
    assert sc["trust"] == 0.9
    assert sc["corroboration"] == 1
    assert sc["extraction"] == "data"


def test_score_entity_medium_trust():
    entity = {
        "provenance": [
            {"source": "dns", "query": "example.com", "fetched_at": "t",
             "evidence_index": 0, "extraction": "data"},
        ]
    }
    sc = provenance_mod.score_entity(entity)
    assert sc["score"] == 0.6
    assert sc["band"] == "medium"


def test_score_entity_query_only_is_capped():
    entity = {
        "provenance": [
            {"source": "rdap", "query": "example.com", "fetched_at": "t",
             "evidence_index": 0, "extraction": "query"},
        ]
    }
    sc = provenance_mod.score_entity(entity)
    assert sc["score"] == 0.45
    assert sc["band"] == "low"
    assert sc["extraction"] == "query"


def test_score_entity_corroboration_bonus():
    entity = {
        "provenance": [
            {"source": "rdap", "query": "example.com", "fetched_at": "t",
             "evidence_index": 0, "extraction": "data"},
            {"source": "asn-geo", "query": "example.com", "fetched_at": "t",
             "evidence_index": 1, "extraction": "data"},
        ]
    }
    sc = provenance_mod.score_entity(entity)
    assert sc["score"] == 1.0  # 0.9 + 0.1 bonus, capped at 1.0
    assert sc["band"] == "high"
    assert sc["corroboration"] == 2


def test_score_entity_unknown_source_low_tier():
    entity = {
        "provenance": [
            {"source": "mystery", "query": "example.com", "fetched_at": "t",
             "evidence_index": 0, "extraction": "data"},
        ]
    }
    sc = provenance_mod.score_entity(entity)
    assert sc["trust"] == 0.3
    assert sc["score"] == 0.3
    assert sc["band"] == "low"


def test_score_entity_empty_provenance():
    sc = provenance_mod.score_entity({"provenance": []})
    assert sc == {"score": 0.0, "band": "low", "trust": 0.0, "corroboration": 0, "extraction": "none"}


def test_band_boundaries():
    assert provenance_mod.band_for_score(0.8) == "high"
    assert provenance_mod.band_for_score(0.79) == "medium"
    assert provenance_mod.band_for_score(0.5) == "medium"
    assert provenance_mod.band_for_score(0.49) == "low"


def test_score_entity_uses_strongest_source():
    entity = {
        "provenance": [
            {"source": "dns", "query": "example.com", "fetched_at": "t",
             "evidence_index": 0, "extraction": "data"},
            {"source": "rdap", "query": "example.com", "fetched_at": "t",
             "evidence_index": 1, "extraction": "data"},
        ]
    }
    sc = provenance_mod.score_entity(entity)
    # strongest source wins (rdap 0.9), not the average
    assert sc["trust"] == 0.9
    assert sc["corroboration"] == 2
    assert sc["score"] == 1.0
