# LitReviewAI Skills

This repository packages installable agent skills for literature-review automation.

The current skill is `write-literature-review`: an end-to-end workflow that takes a research topic and produces a screened reference corpus, a concept-reference knowledge graph, and a publish-level literature review grounded in the selected papers.

## Install

Clone the repository first:

```bash
git clone https://github.com/Zsun79/LitReviewAI.git
cd LitReviewAI
```

Then install the skill using one of these examples:

### Codex

Copy the skill folder into your local Codex skills directory:

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R skills/write-literature-review "${CODEX_HOME:-$HOME/.codex}/skills/"
```

Restart Codex after installation so the skill is discovered.

### Claude

Claude currently documents custom skill installation through the app UI as a ZIP upload. Package the skill folder:

```bash
cd skills
zip -r write-literature-review.zip write-literature-review
```

Then in Claude:

1. Open `Customize > Skills`.
2. Click `+`.
3. Choose `Upload a skill`.
4. Upload `write-literature-review.zip`.

This repository uses a standard skill layout centered on `SKILL.md`, plus optional `references/` and `scripts/` directories, so it should also be adaptable to other agents that support the same Agent Skills-style format.

## Use

Invoke the skill explicitly:

```text
Use $write-literature-review to write a literature review on retrieval-augmented generation for scientific discovery.
```

For best results, include:

- Research topic and nearby synonyms.
- Target field or venue.
- Time window.
- Inclusion and exclusion criteria.
- Desired review style, such as narrative review, systematic review, survey, or related work section.
- Whether CORE full-text lookup should use an API key.

## Expected Outputs

The skill is designed to produce these artifacts in a review workspace:

- `references_by_subarea.md`: included papers grouped by subarea.
- `included_references.jsonl`: screened reference corpus used as the citation boundary.
- `knowledge_graph.json`: graph-ready nodes and edges.
- `knowledge_graph.md`: readable concept and reference map.
- `literature_review.md`: publish-level review draft.
- `screening_log.csv`: inclusion/exclusion status and reasons.

## Design

The skill uses a hybrid design: deterministic scripts handle high-volume, auditable data operations, while prompt-guided agent judgment handles scholarly interpretation.

Code-based stages:

- Literature metadata search from OpenAlex.
- Full-text discovery through CORE.
- Backward citation chasing.
- Forward citation chasing.
- Similarity expansion.
- Deduplication.
- Graph artifact construction.

Prompt-based stages:

- Scope refinement.
- Borderline screening.
- Subarea taxonomy design.
- Concept, claim, gap, and limitation extraction.
- Final literature-review synthesis.

This split keeps the workflow reproducible where possible without pretending that literature review writing is just data plumbing. The scripts preserve provenance, create JSONL/CSV artifacts, and give the agent stable files to inspect before making higher-level scholarly decisions.

## Skill Layout

```text
skills/write-literature-review/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   └── workflow.md
└── scripts/
    ├── build_knowledge_graph.py
    └── lit_review_pipeline.py
```

`SKILL.md` is the concise skill entry point an agent reads when the skill triggers. `references/workflow.md` contains detailed schemas, prompts, and quality rules. `scripts/` contains standard-library Python tools that can run without extra dependencies.

## Script Examples

Search OpenAlex metadata:

```bash
python skills/write-literature-review/scripts/lit_review_pipeline.py search \
  --topic "retrieval augmented generation for scientific discovery" \
  --out review_workspace \
  --email you@example.com \
  --per-page 100 \
  --pages 2
```

Expand with backward citations, forward citations, and related works:

```bash
python skills/write-literature-review/scripts/lit_review_pipeline.py expand \
  --workspace review_workspace \
  --email you@example.com
```

Look for full text through CORE:

```bash
python skills/write-literature-review/scripts/lit_review_pipeline.py fulltext \
  --workspace review_workspace \
  --core-api-key "$CORE_API_KEY"
```

Build graph artifacts after screening:

```bash
python skills/write-literature-review/scripts/build_knowledge_graph.py \
  --workspace review_workspace
```

## APIs

OpenAlex is used for scholarly metadata, citations, related works, abstracts, venues, authors, DOIs, open-access links, and concepts.

CORE is used as a full-text discovery layer after candidate metadata exists. The skill stores discovery metadata and links by default. Respect paper licenses and CORE rate limits when downloading or storing full text.

## Validation

Validate the skill structure with the Codex skill validator:

```bash
python ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py \
  skills/write-literature-review
```

Check script syntax without writing bytecode:

```bash
python -c 'import ast, pathlib; [ast.parse(pathlib.Path(p).read_text()) for p in ["skills/write-literature-review/scripts/lit_review_pipeline.py", "skills/write-literature-review/scripts/build_knowledge_graph.py"]]; print("syntax ok")'
```

## Notes

Use `included_references.jsonl` as the citation boundary for final writing. The review should not cite papers that are absent from that file. This is the main guardrail against citation drift.
