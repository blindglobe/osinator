"""Graph export — entities → evidence → sources.

Derived from a case's evidence (via the provenance model), never stored.

Nodes:
- entity:<type>:<value> — a merged entity (kind: entity)
- evidence:<index>       — one evidence item (kind: evidence)
- source:<name>          — one adapter name (kind: source)

Edges:
- entity → evidence:<index>  kind: found-in   (attributes: extraction)
- evidence → source:<name>   kind: produced-by

Output is deterministic: nodes are sorted (entities by type/value, evidence
by index, sources alphabetically), edges by (from, to, kind).
"""
from __future__ import annotations

from . import provenance as provenance_mod

GRAPH_VERSION = 1


def graph_for_case(case: dict) -> dict:
    """Build the graph document for a case."""
    entities = provenance_mod.build_provenance(case)
    evidence = case.get("evidence", [])

    nodes: list[dict] = []
    edges: list[dict] = []

    entity_ids = set()
    for e in entities:
        nid = f"entity:{e['type']}:{e['value']}"
        entity_ids.add(nid)
        nodes.append(
            {
                "id": nid,
                "kind": "entity",
                "label": e["value"],
                "entity_type": e["type"],
            }
        )

    evidence_ids = set()
    sources: set[str] = set()
    for i, ev in enumerate(evidence):
        source = ev.get("source", "")
        if not source:
            continue
        sources.add(source)
        evidence_ids.add(i)
        nodes.append(
            {
                "id": f"evidence:{i}",
                "kind": "evidence",
                "label": ev.get("query", ""),
                "source": source,
                "index": i,
                "query": ev.get("query", ""),
                "fetched_at": ev.get("fetched_at", ""),
            }
        )
        edges.append(
            {"from": f"evidence:{i}", "to": f"source:{source}", "kind": "produced-by"}
        )

    for source in sorted(sources):
        nodes.append({"id": f"source:{source}", "kind": "source", "label": source})

    # entity → evidence edges (one per distinct provenance record)
    for e in entities:
        nid = f"entity:{e['type']}:{e['value']}"
        for rec in e.get("provenance", []):
            idx = rec.get("evidence_index")
            if idx is None or idx not in evidence_ids:
                continue
            edges.append(
                {
                    "from": nid,
                    "to": f"evidence:{idx}",
                    "kind": "found-in",
                    "extraction": rec.get("extraction", "data"),
                }
            )

    # sort nodes: entities (type, value), evidence (index), sources (label)
    entities_nodes = sorted(
        (n for n in nodes if n["kind"] == "entity"),
        key=lambda n: (n["entity_type"], n["label"]),
    )
    evidence_nodes = sorted(
        (n for n in nodes if n["kind"] == "evidence"),
        key=lambda n: n["index"],
    )
    source_nodes = sorted(
        (n for n in nodes if n["kind"] == "source"),
        key=lambda n: n["label"],
    )
    nodes = entities_nodes + evidence_nodes + source_nodes

    edges.sort(key=lambda e: (e["from"], e["to"], e["kind"], e.get("extraction", "")))

    return {
        "version": GRAPH_VERSION,
        "case_id": case.get("id", ""),
        "nodes": nodes,
        "edges": edges,
    }


def _dot_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def to_dot(graph: dict) -> str:
    """Render a graph document as DOT."""
    case_id = graph.get("case_id", "case")
    lines = [f'digraph "case-{_dot_escape(case_id)}" {{', "  graph [rankdir=LR];"]

    for n in graph.get("nodes", []):
        label = _dot_escape(n.get("label", ""))
        if n["kind"] == "entity":
            shape = "box"
        elif n["kind"] == "source":
            shape = "ellipse"
        else:
            shape = "plaintext"
        lines.append(f'  "{_dot_escape(n["id"])}" [label="{label}", shape={shape}];')

    for e in graph.get("edges", []):
        label = e.get("extraction", e.get("kind", ""))
        lines.append(f'  "{_dot_escape(e["from"])}" -> "{_dot_escape(e["to"])}" [label="{_dot_escape(label)}"];')

    lines.append("}")
    return "\n".join(lines) + "\n"
