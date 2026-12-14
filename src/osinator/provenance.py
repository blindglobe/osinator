"""Provenance model storage.

Provenance is derived data: it is rebuilt from a case's evidence on demand,
never written back into the case file (the case schema is unchanged). The
derived model is stored as a local-only sidecar — same discipline as the
audit log: never in the shared cases repo. Default location:
$XDG_STATE_HOME/osinator/provenance/<case_id>.json (overridable via the
provenance_dir config key).

The stored document is a JSON object:

    {
      "version": 1,
      "case_id": "<id>",
      "generated_at": "<ISO-8601>",
      "entities": [
        {"type": "domain", "value": "example.com",
         "variants": ["example.com", "www.example.com"],
         "provenance": [<record>, ...]}
      ]
    }

Structured provenance record — implemented shape (approach b):

    {
      "source": "github",       # adapter name (as recorded in the case evidence)
      "query": "acme",          # the query that produced the evidence
      "fetched_at": "...",      # ISO-8601, canonical UTC (structured_record)
      "evidence_index": 3,      # position of the evidence item in the case file
      "extraction": "data",     # "query" | "data" — where the entity was found
      # "trust": "high",        # OPTIONAL — source-reliability tier is computed
                             # by score_entity(), never stored
    }

Approach (b): keep the case file schema unchanged (no breaking change for
teammates) and store provenance as a local sidecar, rebuilt on demand. A
structured record references the evidence item by index now; a content hash
(sha256 of the canonical evidence JSON) is the natural upgrade when the
integrity work in Epic 10 lands — it makes records stable against evidence
reordering or deletion, which an index is not. Evidence items do not get an
id field; the index is derived data, not schema. structured_record() builds
and validates every record — nothing is stored unvalidated.

Merge key — implemented (approach c): (type, normalized_value), via
normalize.merge_key().

    Merge on (type, normalized_value), with two rules:
      - provenance is a set of distinct records — one per (source, query,
        fetched_at, evidence_index, extraction) — so multiplicity is kept
        and distinct evidence items never collapse into one record;
      - distinct-source corroboration is computed from the provenance list
        (corroboration(entity)) rather than stored, so the merge key never
        has to change when confidence scoring lands (see score_entity()).

    Rejected alternatives: merging on (type, value, extraction) or
    (type, value, trust) splits one logical entity across buckets and makes
    the timeline/graph views (#9/#10) disagree with the entity list.
    """
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import normalize as normalize_mod
from .case import now_iso

PROVENANCE_VERSION = 1

EXTRACTION_VALUES = ("query", "data")

RECORD_FIELDS = ("source", "query", "fetched_at", "evidence_index", "extraction")


def structured_record(
    source: str,
    query: str,
    fetched_at: str = "",
    evidence_index: int | None = None,
    extraction: str = "data",
) -> dict:
    """Build and validate one structured provenance record.

    Raises ValueError on a missing source or query, an unknown extraction
    value, or an unparseable evidence_index. fetched_at is canonicalized to
    UTC ISO-8601; unparseable values are kept as-is (never silently dropped).
    """
    if not source or not str(source).strip():
        raise ValueError("provenance record requires a source")
    if not query or not str(query).strip():
        raise ValueError("provenance record requires a query")
    ext = (extraction or "data").strip().lower()
    if ext not in EXTRACTION_VALUES:
        raise ValueError(f"unknown extraction: {extraction!r} (expected one of {EXTRACTION_VALUES})")
    if evidence_index is not None:
        evidence_index = int(evidence_index)
    canon = _canonical_timestamp(fetched_at or "")
    return {
        "source": str(source).strip(),
        "query": str(query).strip(),
        "fetched_at": canon if canon else (fetched_at or ""),
        "evidence_index": evidence_index,
        "extraction": ext,
    }


def corroboration(entity: dict) -> int:
    """Distinct source count for an entity — computed, never stored."""
    return len({p.get("source") for p in entity.get("provenance", []) if p.get("source")})


# Confidence scoring (Epic 2, #8). Scored per finding (a merged entity):
# source trust + consistency. Computed, never stored — the merge key never
# has to change when scoring arrives, and the stored document stays a
# provenance record set.
#
# Source trust tiers (default for unknown sources: LOW_TIER):
#   high   0.9 — authoritative registries / geo (rdap, asn-geo)
#   medium 0.6 — passive observation / corroborating signals (dns, subdomains,
#                github, urlhaus, otx, breach-db)
#   low    0.3 — anything else (unknown source)
#
# Formula:
#   trust       = max tier across the finding's provenance records
#   distinct    = corroboration(entity) — distinct source count
#   data_factor = 1.0 if any record was extracted from evidence data,
#                 0.5 if the entity only appears in query text
#   score       = min(1.0, trust * data_factor + 0.1 * (distinct - 1))
#
# Bands: high >= 0.8, medium >= 0.5, low < 0.5.
HIGH_TIER = 0.9
MEDIUM_TIER = 0.6
LOW_TIER = 0.3
CORROBORATION_BONUS = 0.1

SOURCE_TIERS = {
    "rdap": HIGH_TIER,
    "asn-geo": HIGH_TIER,
    "dns": MEDIUM_TIER,
    "subdomains": MEDIUM_TIER,
    "github": MEDIUM_TIER,
    "urlhaus": MEDIUM_TIER,
    "otx": MEDIUM_TIER,
    "breach-db": MEDIUM_TIER,
}


def source_tier(source: str) -> float:
    """Trust tier for an adapter name (unknown sources → LOW_TIER)."""
    return SOURCE_TIERS.get(source or "", LOW_TIER)


def band_for_score(score: float) -> str:
    if score >= 0.8:
        return "high"
    if score >= 0.5:
        return "medium"
    return "low"


def score_entity(entity: dict) -> dict:
    """Score one finding (a merged entity) by source trust + consistency.

    Returns {"score", "band", "trust", "corroboration", "extraction"}.
    Query-text-only findings are capped by the data factor — the query is
    often the case target, not evidence.
    """
    provenance = entity.get("provenance", [])
    distinct = corroboration(entity)
    if not provenance:
        return {"score": 0.0, "band": "low", "trust": 0.0, "corroboration": 0, "extraction": "none"}
    trust = max(source_tier(p.get("source", "")) for p in provenance)
    has_data = any(p.get("extraction") == "data" for p in provenance)
    data_factor = 1.0 if has_data else 0.5
    score = min(1.0, trust * data_factor + CORROBORATION_BONUS * (distinct - 1))
    return {
        "score": round(score, 3),
        "band": band_for_score(score),
        "trust": trust,
        "corroboration": distinct,
        "extraction": "data" if has_data else "query",
    }


def provenance_path(directory: Path, case_id: str) -> Path:
    """Location of the stored provenance document for a case."""
    return Path(directory) / f"{case_id}.json"


def build_provenance(case: dict) -> list[dict]:
    """Derive structured provenance records from a case's evidence."""
    return normalize_mod.entities_for_case(case)


def _canonical_timestamp(value: str) -> str | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def cleanup_provenance(records: list[dict]) -> list[dict]:
    """Normalize and dedupe a flat list of provenance records.

    - drops records with an empty source or query
    - canonicalizes fetched_at to UTC ISO-8601 (unparseable values are kept
      as-is — dropping them would silently lose provenance)
    - dedupes identical records
    - sorts deterministically
    """
    out: list[dict] = []
    seen: set = set()
    for r in records:
        try:
            rec = structured_record(
                source=r.get("source", ""),
                query=r.get("query", ""),
                fetched_at=r.get("fetched_at", ""),
                evidence_index=r.get("evidence_index"),
                extraction=r.get("extraction", "data"),
            )
        except (ValueError, TypeError):
            continue
        key = (rec["source"], rec["query"], rec["fetched_at"], rec["evidence_index"], rec["extraction"])
        if key in seen:
            continue
        seen.add(key)
        out.append(rec)
    out.sort(key=lambda r: (r["source"], r["query"], r["fetched_at"], str(r["evidence_index"]), r["extraction"]))
    return out


def cleanup_entities(entities: list[dict]) -> list[dict]:
    """Apply cleanup_provenance to each entity's provenance list."""
    out = []
    for e in entities:
        out.append(
            {
                "type": e["type"],
                "value": e["value"],
                "variants": sorted(e.get("variants", [])),
                "provenance": cleanup_provenance(e.get("provenance", [])),
            }
        )
    return out


def build_provenance_doc(case_id: str, entities: list[dict]) -> dict:
    """Build the stored provenance document for a case."""
    return {
        "version": PROVENANCE_VERSION,
        "case_id": case_id,
        "generated_at": now_iso(),
        "entities": cleanup_entities(entities),
    }


def save_provenance(doc: dict, directory: Path) -> Path:
    """Write a provenance document to the sidecar store. Returns the path."""
    if doc.get("version") != PROVENANCE_VERSION:
        raise ValueError(f"unsupported provenance version: {doc.get('version')!r}")
    if not doc.get("case_id"):
        raise ValueError("provenance document is missing case_id")
    if not isinstance(doc.get("entities"), list):
        raise ValueError("provenance document is missing entities")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    p = provenance_path(directory, doc["case_id"])
    p.write_text(json.dumps(doc, indent=2) + "\n")
    return p


def load_provenance(case_id: str, directory: Path) -> list[dict] | None:
    """Read the stored provenance entities for a case, or None if absent."""
    p = provenance_path(directory, case_id)
    if not p.exists():
        return None
    doc = json.loads(p.read_text())
    if doc.get("version") != PROVENANCE_VERSION:
        raise ValueError(
            f"unsupported provenance version: {doc.get('version')!r} (expected {PROVENANCE_VERSION})"
        )
    if doc.get("case_id") != case_id:
        raise ValueError(f"provenance file {p} is for case {doc.get('case_id')!r}, not {case_id!r}")
    entities = doc.get("entities")
    if not isinstance(entities, list):
        raise ValueError(f"malformed provenance file {p}: 'entities' is not a list")
    return entities
