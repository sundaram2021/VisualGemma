---
license: cc-by-4.0
task_categories:
- text-generation
tags:
- manim
- education
- visualgemma
---

# VisualGemma-SFT v1 (frozen export)

371 verified rows across 14 training families (quota: max 16 accepted rows
per family + code-skeleton), exported from 1,631 deterministic candidates.
Every row has a successful render receipt within the duration tolerance.
Of the 371 rows, 170 passed the first vision judge; 201 were rejected by
that judge and accepted on review by `moonshotai/Kimi-K3.1-Pro`. Those
201 decisions are disputed. The deterministic verifier covered 368 rows;
three pilot scenes were outside its scope. These are silent clips with
written scripts, so the labels do not establish audio synchronization.
Two code templates account for 336 rows. The later audit flagged five
vector scenes and one stack narration for review (see `audit_labels.py`).

Pipeline detail and per-run evidence: `pilot-run/quality-gates-v1.md` in the
VisualGemma repository. `manifest.json` pins the train file hash and the
evidence run IDs. The 12-row `benchmark.jsonl` is held out and never trained on.

Provenance: original programmatic lessons (`original-curriculum` /
`original-pilot` sources). Knowledge grounding via `knowledge.jsonl`
(Firecrawl-collected references, original factual summaries).
