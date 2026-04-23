---
name: write-literature-review
description: End-to-end scholarly literature review workflow for a research topic, including OpenAlex metadata search, CORE full-text discovery, backward and forward citation chasing, similarity expansion, deduplication, screening, subarea classification, knowledge graph construction, and publish-level review writing. Use when the user asks to find papers, organize a reference corpus, map concepts to sources, build a literature-review knowledge graph, or draft a rigorous literature review from scholarly evidence.
---

# Write Literature Review

## Overview

Use this skill to turn a research topic into three linked deliverables: a screened and classified reference list, a concept-reference knowledge graph, and a publish-level literature review grounded only in the selected references.

## Workflow

1. Clarify scope: topic, target venue/field, years, inclusion/exclusion criteria, desired review type, and output format. If unclear, make conservative assumptions and record them in `review_plan.md`.
2. Run literature metadata search with OpenAlex:

   ```bash
   python /path/to/write-literature-review/scripts/lit_review_pipeline.py search --topic "TOPIC" --out review_workspace --email you@example.com
   ```

3. Expand the candidate set with backward citations, forward citations, and similarity expansion:

   ```bash
   python /path/to/write-literature-review/scripts/lit_review_pipeline.py expand --workspace review_workspace --email you@example.com
   ```

4. Retrieve full text where available from open-access links and CORE. Never treat unavailable full text as exclusion by itself; screen on metadata if needed.
5. Deduplicate and screen candidates. Use scripts for deterministic duplicate clustering, then use agent judgment for inclusion/exclusion decisions. Record every exclusion reason.
6. Classify included papers into subareas. Use field-specific labels derived from paper abstracts, concepts, venues, methods, and citation neighborhoods.
7. Build the knowledge graph:

   ```bash
   python /path/to/write-literature-review/scripts/build_knowledge_graph.py --workspace review_workspace
   ```

8. Write the review from the included reference list and graph only. Do not cite papers absent from `included_references.jsonl`.

## Deliverables

Produce these files unless the user asks for a different format:

- `references_by_subarea.md`: all included papers, grouped by subarea, with DOI/OpenAlex/CORE links where available.
- `knowledge_graph.md`: concepts, claims, methods, datasets, findings, limitations, and explicit links to reference IDs.
- `knowledge_graph.json`: graph nodes and edges for downstream visualization.
- `literature_review.md`: publish-level narrative with introduction, taxonomy, synthesis, comparison, gaps, future work, and references.
- `screening_log.csv`: included/excluded status and reasons.

## Subtasks

Use code-based subtasks for operations that should be repeatable and auditable:

- Literature metadata search: `scripts/lit_review_pipeline.py search`
- Full literature search: `scripts/lit_review_pipeline.py fulltext`
- Backward citation chasing: `scripts/lit_review_pipeline.py expand --backward`
- Forward citation chasing: `scripts/lit_review_pipeline.py expand --forward`
- Similarity expansion: `scripts/lit_review_pipeline.py expand --similar`
- Deduplication: `scripts/lit_review_pipeline.py dedupe`
- Graph construction: `scripts/build_knowledge_graph.py`

Use prompt-based judgment for operations where field interpretation matters:

- Screening borderline papers.
- Naming and merging subareas.
- Extracting nuanced claims, assumptions, limitations, and relationships.
- Writing the final synthesis.

## Screening Rules

- Prefer recall during search and precision during screening.
- Keep provenance for every candidate: seed keyword, expansion type, source API, and parent work if applicable.
- Deduplicate by DOI first, then normalized title, then OpenAlex ID, then fuzzy title/year/author similarity.
- Require every included paper to have a stable reference ID, title, year, authors, source, and inclusion rationale.
- Separate "not accessible full text" from "not relevant"; do not conflate access with relevance.

## Writing Rules

- Ground every substantive claim in one or more included reference IDs.
- Cite only papers in `included_references.jsonl`.
- Organize the review around concepts, methods, evidence, and disagreements rather than paper-by-paper summaries.
- Include a transparent search protocol section if the user wants a formal review style.
- Mark weak evidence, contested findings, and missing full text explicitly.

## References

Read `references/workflow.md` for detailed task prompts, output schemas, screening guidance, and API notes before running a substantial review.
