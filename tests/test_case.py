"""Local tests for case files: creation, validation, evidence, round trip."""
from __future__ import annotations

import json

import pytest

from osinator import case as case_mod


def test_new_save_load_round_trip(tmp_path):
    case = case_mod.new_case("Test case", "example.com", "tester")
    p = case_mod.save_case(case, tmp_path)
    assert p.exists()
    loaded = case_mod.load_case(case["id"], tmp_path)
    assert loaded == case


def test_load_invalid_case_raises(tmp_path):
    (tmp_path / "cases").mkdir()
    (tmp_path / "cases" / "bad.json").write_text(json.dumps({"id": "bad"}))
    with pytest.raises(Exception):
        case_mod.load_case("bad", tmp_path)


def test_list_cases_skips_malformed(tmp_path):
    good = case_mod.new_case("Good", "example.com", "tester")
    case_mod.save_case(good, tmp_path)
    (tmp_path / "cases" / "broken.json").write_text("not json")
    cases = case_mod.list_cases(tmp_path)
    assert [c["id"] for c in cases] == [good["id"]]


def test_append_evidence(tmp_path):
    case = case_mod.new_case("T", "example.com", "tester")
    before = case["updated_at"]
    case = case_mod.append_evidence(
        case, source="dns", query="example.com", data={"Status": 0}
    )
    assert len(case["evidence"]) == 1
    assert case["evidence"][0]["source"] == "dns"
    assert case["evidence"][0]["data"] == {"Status": 0}
    assert case["updated_at"] >= before


def test_search_cases_filters():
    cases = [
        {"id": "a1", "title": "Alpha", "target": "alpha.com", "owner": "alice"},
        {"id": "b2", "title": "Beta", "target": "beta.org", "owner": "bob"},
        {"id": "c3", "title": "Gamma", "target": "alpha.net", "owner": "alice"},
    ]
    assert [c["id"] for c in case_mod.search_cases(cases, target="alpha")] == ["a1", "c3"]
    assert [c["id"] for c in case_mod.search_cases(cases, owner="alice")] == ["a1", "c3"]
    assert [c["id"] for c in case_mod.search_cases(cases, title="beta")] == ["b2"]
    assert [c["id"] for c in case_mod.search_cases(cases, case_id="b2")] == ["b2"]
    assert case_mod.search_cases(cases, target="alpha", owner="bob") == []
    assert case_mod.search_cases(cases) == cases


def test_new_case_defaults_and_tags():
    c = case_mod.new_case("t", "tgt", "o")
    assert c["status"] == "open"
    assert c["tags"] == []

    c = case_mod.new_case("t", "tgt", "o", tags=["beta", "alpha", "beta"], status="closed")
    assert c["status"] == "closed"
    assert c["tags"] == ["alpha", "beta"]  # deduped + sorted


def test_new_case_rejects_bad_status():
    with pytest.raises(ValueError, match="status must be one of"):
        case_mod.new_case("t", "tgt", "o", status="bogus")


def test_schema_rejects_bad_status_and_tags(tmp_path):
    c = case_mod.new_case("t", "tgt", "o", tags=["a", "b"], status="open")
    c["status"] = "bogus"
    with pytest.raises(Exception):
        case_mod.validate(c)

    c = case_mod.new_case("t", "tgt", "o", tags=["a", "b"], status="open")
    c["tags"] = ["a", "a"]
    with pytest.raises(Exception):
        case_mod.validate(c)


def test_schema_accepts_legacy_case_without_tags_status():
    c = case_mod.new_case("t", "tgt", "o")
    del c["tags"], c["status"]
    case_mod.validate(c)  # must still validate


def test_search_cases_tags():
    cases = [
        {"id": "a1", "title": "Alpha", "target": "alpha.com", "owner": "alice", "tags": ["infra", "vpn"]},
        {"id": "b2", "title": "Beta", "target": "beta.org", "owner": "bob", "tags": ["vpn"]},
        {"id": "c3", "title": "Gamma", "target": "gamma.net", "owner": "alice"},  # no tags
    ]
    assert [c["id"] for c in case_mod.search_cases(cases, tags=["vpn"])] == ["a1", "b2"]
    assert [c["id"] for c in case_mod.search_cases(cases, tags=["infra", "vpn"])] == ["a1"]
    assert [c["id"] for c in case_mod.search_cases(cases, tags=["VPN"])] == ["a1", "b2"]
    assert case_mod.search_cases(cases, tags=["missing"]) == []


def test_new_case_defaults_notes():
    c = case_mod.new_case("t", "tgt", "o")
    assert c["notes"] == ""


def test_schema_rejects_non_string_notes():
    c = case_mod.new_case("t", "tgt", "o")
    c["notes"] = 123
    with pytest.raises(Exception):
        case_mod.validate(c)


def test_schema_accepts_legacy_case_without_notes():
    c = case_mod.new_case("t", "tgt", "o")
    del c["notes"]
    case_mod.validate(c)  # must still validate


def test_attach_file_dedup_and_schema(tmp_path):
    f = tmp_path / "evidence.txt"
    f.write_text("raw evidence content")
    case = case_mod.new_case("t", "tgt", "o")
    repo = tmp_path / "repo"

    record = case_mod.attach_file(case, f, repo)
    assert record["filename"] == "evidence.txt"
    assert record["size"] == len("raw evidence content")
    assert (repo / "attachments" / record["sha256"]).exists()
    assert case["attachments"][0]["sha256"] == record["sha256"]

    # attaching the same content again does not duplicate the record
    record2 = case_mod.attach_file(case, f, repo)
    assert record2["sha256"] == record["sha256"]
    assert len(case["attachments"]) == 1

    case_mod.validate(case)  # must validate


def test_attach_file_missing(tmp_path):
    case = case_mod.new_case("t", "tgt", "o")
    with pytest.raises(FileNotFoundError):
        case_mod.attach_file(case, tmp_path / "nope.txt", tmp_path / "repo")
