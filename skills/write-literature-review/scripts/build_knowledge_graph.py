#!/usr/bin/env python3
"""Create graph-ready files from included literature-review references."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "using",
    "based",
    "review",
    "study",
    "studies",
    "analysis",
    "approach",
    "method",
    "methods",
}


def iter_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def stable_ref_id(index: int) -> str:
    return f"R{index:04d}"


def included_rows(workspace: Path) -> list[dict[str, Any]]:
    included_path = workspace / "included_references.jsonl"
    if included_path.exists():
        return iter_jsonl(included_path)
    rows = iter_jsonl(workspace / "deduped_candidates.jsonl")
    return [row for row in rows if (row.get("screening") or {}).get("status") == "include"]


def concept_terms(row: dict[str, Any]) -> list[str]:
    terms = []
    terms.extend(row.get("concepts") or [])
    terms.extend(row.get("keywords") or [])
    title_words = re.findall(r"[A-Za-z][A-Za-z0-9-]{3,}", row.get("title") or "")
    terms.extend(w for w in title_words if w.lower() not in STOPWORDS)
    normalized = []
    seen = set()
    for term in terms:
        clean = re.sub(r"\s+", " ", str(term)).strip()
        key = clean.lower()
        if clean and key not in seen:
            normalized.append(clean)
            seen.add(key)
    return normalized[:20]


def build_graph(rows: list[dict[str, Any]]) -> dict[str, Any]:
    nodes = []
    edges = []
    concept_sources: dict[str, set[str]] = defaultdict(set)
    for idx, row in enumerate(rows, 1):
        ref_id = row.get("ref_id") or stable_ref_id(idx)
        row["ref_id"] = ref_id
        nodes.append(
            {
                "id": ref_id,
                "type": "paper",
                "label": row.get("title", ref_id),
                "year": row.get("year"),
                "doi": row.get("doi"),
                "venue": row.get("venue"),
            }
        )
        for term in concept_terms(row):
            concept_id = "C:" + re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")
            concept_sources[concept_id].add(ref_id)
            edges.append({"source": ref_id, "target": concept_id, "type": "studies"})
    for concept_id, refs in sorted(concept_sources.items()):
        label = concept_id[2:].replace("-", " ")
        nodes.append({"id": concept_id, "type": "concept", "label": label, "source_papers": sorted(refs)})
    return {"nodes": nodes, "edges": edges}


def write_references_by_subarea(workspace: Path, rows: list[dict[str, Any]]) -> None:
    by_subarea: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        subarea = row.get("subarea") or row.get("primary_subarea") or "Unclassified"
        by_subarea[subarea].append(row)
    lines = ["# References by Subarea", ""]
    for subarea, items in sorted(by_subarea.items()):
        lines.extend([f"## {subarea}", ""])
        for row in items:
            authors = ", ".join((row.get("authors") or [])[:6])
            suffix = " et al." if len(row.get("authors") or []) > 6 else ""
            year = row.get("year") or "n.d."
            title = row.get("title") or "Untitled"
            venue = row.get("venue") or ""
            doi = row.get("doi") or row.get("id") or ""
            lines.append(f"- [{row.get('ref_id')}] {authors}{suffix} ({year}). {title}. {venue}. {doi}".strip())
        lines.append("")
    (workspace / "references_by_subarea.md").write_text("\n".join(lines), encoding="utf-8")


def write_graph_markdown(workspace: Path, graph: dict[str, Any]) -> None:
    concepts = [n for n in graph["nodes"] if n["type"] == "concept"]
    top = sorted(concepts, key=lambda n: len(n.get("source_papers", [])), reverse=True)[:50]
    lines = ["# Knowledge Graph", "", "## Top Concepts", ""]
    for node in top:
        refs = ", ".join(node.get("source_papers", []))
        lines.append(f"- **{node['label']}**: {refs}")
    lines.extend(["", "## Edge Types", "", "- `studies`: paper discusses or uses a concept."])
    (workspace / "knowledge_graph.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    args = parser.parse_args()
    workspace = Path(args.workspace)
    rows = included_rows(workspace)
    graph = build_graph(rows)
    (workspace / "knowledge_graph.json").write_text(json.dumps(graph, indent=2, ensure_ascii=False), encoding="utf-8")
    write_references_by_subarea(workspace, rows)
    write_graph_markdown(workspace, graph)
    print(f"wrote graph with {len(graph['nodes'])} nodes and {len(graph['edges'])} edges")


if __name__ == "__main__":
    main()
