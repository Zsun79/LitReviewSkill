# Literature Review Workflow Reference

## Scope Template

Record these fields in `review_plan.md`:

- Research topic and synonyms.
- Research questions.
- Disciplines and subfields.
- Time window.
- Inclusion criteria.
- Exclusion criteria.
- Minimum evidence needed for inclusion.
- Target writing style.
- Output directory.

## Search Strategy

Start broad, then expand. Use OpenAlex for metadata because it exposes works, abstracts, concepts, references, cited-by counts, related works, open-access locations, DOIs, authors, venues, and publication years. Use CORE to look for full text after candidate metadata exists.

Suggested query sets:

- Exact topic phrase.
- Topic plus method synonyms.
- Topic plus application/domain synonyms.
- Topic plus key concept synonyms.
- Topic plus known benchmark/dataset/system names.

## API Notes

OpenAlex:

- Use `https://api.openalex.org/works`.
- Prefer `search=` for broad text search.
- Use `filter=` for constraints such as year, type, OA status, cited-by count, and OpenAlex IDs.
- Pass `mailto=` when possible for polite-pool behavior.
- Use cursor pagination for larger searches.

CORE:

- Use CORE as a full-text discovery source after metadata search.
- Prefer DOI search when DOI exists, then title search.
- Respect API-key requirements and rate limits.
- Store only links and extracted metadata unless the user's use case and licenses allow full-text storage.

## Candidate JSONL Schema

Each candidate record should include:

```json
{
  "id": "openalex:W...",
  "doi": "https://doi.org/...",
  "title": "...",
  "year": 2025,
  "authors": ["..."],
  "venue": "...",
  "abstract": "...",
  "concepts": ["..."],
  "keywords": ["..."],
  "open_access": {"is_oa": true, "oa_url": "..."},
  "referenced_works": ["https://openalex.org/W..."],
  "related_works": ["https://openalex.org/W..."],
  "source_stage": "seed|backward|forward|similar|core-fulltext",
  "source_query": "...",
  "parent_id": "openalex:W...",
  "screening": {"status": "unscreened", "reason": ""}
}
```

## Screening Prompt

Use this prompt after deduplication:

```text
Given the review scope and candidate metadata, classify each paper as include, exclude, or maybe.
Use the inclusion/exclusion criteria exactly. For every exclude/maybe, write a concise reason.
Preserve the candidate ID. Do not cite or rely on any paper not present in the candidate table.
```

Typical exclusion reasons:

- Out of topic.
- Wrong population/domain.
- Wrong publication type.
- Superseded by extended version.
- Insufficient scholarly evidence.
- Non-English full text if the user requires English-only review.
- Metadata too sparse to judge.

## Subarea Classification Prompt

```text
Cluster included papers into a small taxonomy of subareas. Prefer 4-8 subareas unless the corpus is tiny or very large.
Name each subarea as a research theme, not as a keyword bucket.
For every paper, assign one primary subarea and optional secondary subareas.
Explain the evidence for the assignment using title, abstract, concepts, methods, datasets, venue, and citation neighborhood.
```

## Knowledge Graph Schema

Use these node types:

- `paper`: one included reference.
- `concept`: theory, construct, task, method, dataset, metric, tool, domain, phenomenon.
- `claim`: a synthesized claim supported by papers.
- `gap`: limitation or open problem.

Use these edge types:

- `supports`: paper to claim.
- `uses`: paper to method/dataset/metric/tool.
- `studies`: paper to concept/domain/phenomenon.
- `contrasts_with`: claim to claim or paper to paper.
- `extends`: paper to paper or concept to concept.
- `has_gap`: paper or claim to gap.

Every non-paper node must include at least one `source_papers` entry. Every claim/gap must be traceable to included references.

## Writing Plan

Use this structure unless the user requests another:

1. Title.
2. Abstract or executive summary.
3. Introduction and motivation.
4. Search and selection protocol.
5. Taxonomy of subareas.
6. Thematic synthesis by subarea.
7. Cross-cutting comparison.
8. Knowledge graph synthesis.
9. Gaps and future directions.
10. Conclusion.
11. References.

## Quality Bar

Before finalizing:

- Verify every citation appears in the included reference list.
- Verify every reference in the list is cited or explain why it is background-only.
- Check that the graph contains no concept, claim, or gap without source papers.
- Distinguish primary findings from the reviewer's synthesis.
- Avoid fabricated page numbers, quotes, DOIs, venues, and publication years.
- State search limits and likely blind spots.
