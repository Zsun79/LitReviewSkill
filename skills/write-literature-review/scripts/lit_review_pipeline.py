#!/usr/bin/env python3
"""Search and expand literature-review candidate corpora."""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


OPENALEX_WORKS = "https://api.openalex.org/works"
CORE_SEARCH = "https://api.core.ac.uk/v3/search/works/"


def request_json(url: str, headers: dict[str, str] | None = None, retries: int = 3) -> dict[str, Any]:
    headers = headers or {}
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": "write-literature-review-skill", **headers})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("unreachable")


def abstract_from_inverted_index(index: dict[str, list[int]] | None) -> str:
    if not index:
        return ""
    words: list[tuple[int, str]] = []
    for word, positions in index.items():
        for position in positions:
            words.append((position, word))
    return " ".join(word for _, word in sorted(words))


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def normalize_work(raw: dict[str, Any], source_stage: str, source_query: str = "", parent_id: str = "") -> dict[str, Any]:
    authors = []
    for item in raw.get("authorships") or []:
        author = item.get("author") or {}
        if author.get("display_name"):
            authors.append(author["display_name"])
    primary_location = raw.get("primary_location") or {}
    source = (primary_location.get("source") or {}).get("display_name") or raw.get("host_venue", {}).get("display_name") or ""
    concepts = [c.get("display_name") for c in raw.get("concepts", []) if c.get("display_name")]
    keywords = [k.get("display_name") for k in raw.get("keywords", []) if k.get("display_name")]
    return {
        "id": raw.get("id", ""),
        "doi": raw.get("doi", ""),
        "title": raw.get("title") or raw.get("display_name") or "",
        "year": raw.get("publication_year"),
        "authors": authors,
        "venue": source,
        "abstract": abstract_from_inverted_index(raw.get("abstract_inverted_index")),
        "concepts": concepts,
        "keywords": keywords,
        "open_access": raw.get("open_access") or {},
        "referenced_works": raw.get("referenced_works") or [],
        "related_works": raw.get("related_works") or [],
        "cited_by_count": raw.get("cited_by_count"),
        "source_stage": source_stage,
        "source_query": source_query,
        "parent_id": parent_id,
        "screening": {"status": "unscreened", "reason": ""},
    }


def iter_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def merge_candidates(workspace: Path, new_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = iter_jsonl(workspace / "candidates.jsonl")
    rows.extend(new_rows)
    write_jsonl(workspace / "candidates.jsonl", rows)
    return rows


def search_openalex(topic: str, email: str, per_page: int, pages: int, from_year: int | None, to_year: int | None) -> list[dict[str, Any]]:
    rows = []
    cursor = "*"
    filters = []
    if from_year:
        filters.append(f"from_publication_date:{from_year}-01-01")
    if to_year:
        filters.append(f"to_publication_date:{to_year}-12-31")
    for _ in range(pages):
        params = {"search": topic, "per-page": str(per_page), "cursor": cursor, "sort": "cited_by_count:desc"}
        if email:
            params["mailto"] = email
        if filters:
            params["filter"] = ",".join(filters)
        data = request_json(OPENALEX_WORKS + "?" + urllib.parse.urlencode(params))
        for raw in data.get("results", []):
            rows.append(normalize_work(raw, "seed", topic))
        cursor = (data.get("meta") or {}).get("next_cursor")
        if not cursor:
            break
        time.sleep(0.15)
    return rows


def fetch_openalex_ids(ids: list[str], email: str, stage: str, parent_id: str = "") -> list[dict[str, Any]]:
    cleaned = [i.rsplit("/", 1)[-1] for i in ids if i]
    rows = []
    for chunk_start in range(0, len(cleaned), 50):
        chunk = cleaned[chunk_start : chunk_start + 50]
        params = {"filter": "openalex:" + "|".join(chunk), "per-page": str(len(chunk))}
        if email:
            params["mailto"] = email
        data = request_json(OPENALEX_WORKS + "?" + urllib.parse.urlencode(params))
        rows.extend(normalize_work(raw, stage, parent_id, parent_id) for raw in data.get("results", []))
        time.sleep(0.15)
    return rows


def forward_citations(openalex_id: str, email: str, limit: int) -> list[dict[str, Any]]:
    work_id = openalex_id.rsplit("/", 1)[-1]
    params = {"filter": f"cites:{work_id}", "per-page": str(min(limit, 200)), "sort": "cited_by_count:desc"}
    if email:
        params["mailto"] = email
    data = request_json(OPENALEX_WORKS + "?" + urllib.parse.urlencode(params))
    return [normalize_work(raw, "forward", openalex_id, openalex_id) for raw in data.get("results", [])[:limit]]


def dedupe_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for row in rows:
        doi = (row.get("doi") or "").lower().replace("https://doi.org/", "").strip()
        title = normalize_title(row.get("title", ""))
        key = f"doi:{doi}" if doi else f"title:{title}"
        if key.endswith(":"):
            continue
        if key in seen:
            seen[key].setdefault("duplicate_sources", []).append(
                {"source_stage": row.get("source_stage"), "source_query": row.get("source_query"), "parent_id": row.get("parent_id")}
            )
            for field in ("abstract", "doi", "venue"):
                if not seen[key].get(field) and row.get(field):
                    seen[key][field] = row[field]
        else:
            seen[key] = row
    return list(seen.values())


def write_screening_csv(workspace: Path, rows: list[dict[str, Any]]) -> None:
    path = workspace / "screening_log.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "title", "year", "status", "reason", "source_stage", "doi"])
        writer.writeheader()
        for row in rows:
            screening = row.get("screening") or {}
            writer.writerow(
                {
                    "id": row.get("id", ""),
                    "title": row.get("title", ""),
                    "year": row.get("year", ""),
                    "status": screening.get("status", "unscreened"),
                    "reason": screening.get("reason", ""),
                    "source_stage": row.get("source_stage", ""),
                    "doi": row.get("doi", ""),
                }
            )


def cmd_search(args: argparse.Namespace) -> None:
    workspace = Path(args.out)
    rows = merge_candidates(workspace, search_openalex(args.topic, args.email, args.per_page, args.pages, args.from_year, args.to_year))
    deduped = dedupe_rows(rows)
    write_jsonl(workspace / "deduped_candidates.jsonl", deduped)
    write_screening_csv(workspace, deduped)
    print(f"wrote {len(rows)} candidates and {len(deduped)} deduped records to {workspace}")


def cmd_expand(args: argparse.Namespace) -> None:
    workspace = Path(args.workspace)
    seeds = dedupe_rows(iter_jsonl(workspace / "deduped_candidates.jsonl") or iter_jsonl(workspace / "candidates.jsonl"))
    expanded: list[dict[str, Any]] = []
    for seed in seeds[: args.seed_limit]:
        if args.backward:
            expanded.extend(fetch_openalex_ids(seed.get("referenced_works", [])[: args.backward_limit], args.email, "backward", seed.get("id", "")))
        if args.forward and seed.get("id"):
            expanded.extend(forward_citations(seed["id"], args.email, args.forward_limit))
        if args.similar:
            expanded.extend(fetch_openalex_ids(seed.get("related_works", [])[: args.similar_limit], args.email, "similar", seed.get("id", "")))
    rows = merge_candidates(workspace, expanded)
    deduped = dedupe_rows(rows)
    write_jsonl(workspace / "deduped_candidates.jsonl", deduped)
    write_screening_csv(workspace, deduped)
    print(f"added {len(expanded)} expansion records; {len(deduped)} deduped total")


def cmd_fulltext(args: argparse.Namespace) -> None:
    workspace = Path(args.workspace)
    headers = {"Authorization": f"Bearer {args.core_api_key}"} if args.core_api_key else {}
    rows = dedupe_rows(iter_jsonl(workspace / "deduped_candidates.jsonl") or iter_jsonl(workspace / "candidates.jsonl"))
    fulltext_hits: dict[str, Any] = {}
    for row in rows[: args.limit]:
        query = row.get("doi") or row.get("title")
        if not query:
            continue
        url = CORE_SEARCH + "?" + urllib.parse.urlencode({"q": query, "limit": "3"})
        try:
            fulltext_hits[row.get("id", row.get("title", ""))] = request_json(url, headers=headers)
        except Exception as exc:
            fulltext_hits[row.get("id", row.get("title", ""))] = {"error": str(exc), "query": query}
        time.sleep(args.delay)
    (workspace / "core_fulltext_hits.json").write_text(json.dumps(fulltext_hits, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote CORE full-text discovery results for {len(fulltext_hits)} records")


def cmd_dedupe(args: argparse.Namespace) -> None:
    workspace = Path(args.workspace)
    rows = dedupe_rows(iter_jsonl(workspace / "candidates.jsonl"))
    write_jsonl(workspace / "deduped_candidates.jsonl", rows)
    write_screening_csv(workspace, rows)
    print(f"wrote {len(rows)} deduped records")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    search = sub.add_parser("search")
    search.add_argument("--topic", required=True)
    search.add_argument("--out", required=True)
    search.add_argument("--email", default="")
    search.add_argument("--per-page", type=int, default=100)
    search.add_argument("--pages", type=int, default=2)
    search.add_argument("--from-year", type=int)
    search.add_argument("--to-year", type=int)
    search.set_defaults(func=cmd_search)

    expand = sub.add_parser("expand")
    expand.add_argument("--workspace", required=True)
    expand.add_argument("--email", default="")
    expand.add_argument("--seed-limit", type=int, default=25)
    expand.add_argument("--backward", action=argparse.BooleanOptionalAction, default=True)
    expand.add_argument("--forward", action=argparse.BooleanOptionalAction, default=True)
    expand.add_argument("--similar", action=argparse.BooleanOptionalAction, default=True)
    expand.add_argument("--backward-limit", type=int, default=20)
    expand.add_argument("--forward-limit", type=int, default=20)
    expand.add_argument("--similar-limit", type=int, default=10)
    expand.set_defaults(func=cmd_expand)

    fulltext = sub.add_parser("fulltext")
    fulltext.add_argument("--workspace", required=True)
    fulltext.add_argument("--core-api-key", default="")
    fulltext.add_argument("--limit", type=int, default=100)
    fulltext.add_argument("--delay", type=float, default=1.0)
    fulltext.set_defaults(func=cmd_fulltext)

    dedupe = sub.add_parser("dedupe")
    dedupe.add_argument("--workspace", required=True)
    dedupe.set_defaults(func=cmd_dedupe)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
