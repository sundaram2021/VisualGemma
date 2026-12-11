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
Every row passed: independent deterministic recomputation, successful Manim
render (duration within 20%), first VLM judge, and — where the first judge
vetoed a deterministic-pass row — a calibrated second judge
(`moonshotai/Kimi-K3.1-Pro`, 761 of 843 disagreements overturned).

Pipeline detail and per-run evidence: `pilot-run/quality-gates-v1.md` in the
VisualGemma repository. `manifest.json` pins the train file hash and the
evidence run IDs. The 12-row `benchmark.jsonl` is held out and never trained on.

Provenance: original programmatic lessons (`original-curriculum` /
`original-pilot` sources). Knowledge grounding via `knowledge.jsonl`
(Firecrawl-collected references, original factual summaries).
