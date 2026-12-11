# Quality gates v1 — what changed and why

## Finding: v0's 31 held-back rows were mostly judge false-negatives

Re-running the v0 curriculum artifact (GitHub Actions run 48845677487) through
the new deterministic verifier (`verify_curriculum.py`), which re-parses each
prompt, re-simulates the lesson independently, and compares captions,
narration fragments, and reference checks:

- **68/68 candidates pass deterministic recomputation** (0 failures).
- With the hardened pipeline: 23 accepted (template quota 4 per
  family+skeleton), 14 held by `template_quota`, **30 quarantined as
  `judge_disagreement`** (deterministic trace correct, VLM judge vetoed),
  1 genuine `review_failed`.

The judge saw only 4 frames at 18/43/68/88% of duration. Multi-step families
(binary search, stack, queue, insertion) were starved (comparison-search
0/9) while 2–3-step families passed 100% — the sampler, not the data, was
the bottleneck. Judge notes in the v0 artifact repeatedly contradict the
deterministic traces.

## Gates added (none loosened an acceptance)

1. **Deterministic recomputation gate** (`verify_curriculum.py`, wired into
   `pipeline.py`): a failed recomputation is a hard `deterministic_failed`
   rejection that a VLM pass cannot override. Covers all 8 curriculum
   families; pilot rows are `not_applicable`, not silently passed.
2. **Judge-disagreement quarantine**: deterministic-pass + judge-fail rows
   become `judge_disagreement` — excluded from SFT, preserved for re-judge,
   neither silently discarded nor accepted.
3. **Template skeleton quota** (`--max-per-template`, default 4): identical
   code skeletons with different data literals previously all entered SFT
   (exact-AST dedup never fired). Excess accepted rows are audited as
   `template_quota`.
4. **Normalized near-duplicate benchmark guard**: prompt tokens with data
   literals normalized away; Jaccard ≥ 0.85 vs any benchmark prompt rejects,
   replacing the exact-string-only check.
5. **8-frame contact sheets** (6%…97% of duration, 4×2 grid) in both render
   paths.
6. **Dual-anchor judge calibration**: positive controls must pass all four
   fields (layout/pedagogy now calibrated, previously unchecked) on both a
   2-state anchor and a multi-step stack anchor; both wrong-narration
   negatives must be rejected. One retry on transient judge errors.
7. **Diverse templates**: `CIRCLE_CODE` second visual language for the four
   starved families, with fresh inputs (16 new candidates, 84 total).

## Evaluation plumbing (no GPU spend yet)

`evaluate.py` implements the paired base-vs-adapter protocol on the frozen
12-prompt benchmark: strict JSON/AST parsing, sandbox denylist, offline-
container rendering (refused without `VG_IN_SANDBOX=1`), blind judging (arm
identity never sent), and a paired score whose primary endpoint is
*rendered AND judge-correct on first attempt*. Generations are produced by
`training/eval_on_hf.py` on Hugging Face Jobs (greedy, user-message-only, no
checks leakage); commit the resulting `generations.jsonl` to `eval/` and
dispatch the `evaluate` workflow.

**Not yet measured:** no held-out model performance has been run. The v0
adapter (20-step LoRA pilot) still has no benchmark numbers; claims wait for
the HF Jobs generation + evaluate workflow run.

## First run under the new gates (84 candidates)

GitHub Actions run 48851341732 rendered all 84 candidates offline (including
the 16 new circle-template rows), calibrated `google/gemma-3-27b-it` on both
anchors (it remains the first available model that passes; the two earlier
candidates in the list errored/were unavailable), and exported:

| Status | Rows |
| --- | ---: |
| accepted | 34 |
| template_quota | 15 |
| judge_disagreement | 34 |
| review_failed | 1 |
| deterministic_failed | 0 |

Binary search remains judge-starved (1 accepted, 11 disagreements). The
deterministic gate proves the traces/captions/narration are correct, but
pixels are only sampled frames — whether those scenes are genuinely unclear
or the judge is still sampling transitions cannot be settled from booleans
alone. Those rows stay quarantined (not trained on) until a human audits the
contact sheets, which are now included in the workflow artifact. The judge
was deliberately **not** loosened to raise the pass rate.

## Data collection expansion (144 candidates)

`collect_firecrawl.py` + the **Collect sources with Firecrawl** workflow
implement the planned Firecrawl stage over a fixed, license-recorded source
list (OpenStax CC-BY, NIST DADS, Wikipedia facts-only). Firecrawl runs when
the `FIRECRAWL_API_KEY` repo secret is set; until then the same collector's
direct-fetch fallback produced the raw extracts, and `knowledge.jsonl` now
holds 10 authored, original-summary records (provenance recorded per record).

Six new deterministic training families were added from that knowledge —
bfs-traversal, dfs-traversal, selection-sort, dot-product, gradient-descent,
function-composition — each with 8 base cases (12 for the traversal/sort
families counting circle-template alternates). The full curriculum now
builds **144 candidates across 14 training families**; every row must pass
the independent recomputation gate in CI before it can be rendered. With
perfect fake evidence the export caps at 88 accepted (template quota) —
the live render+judge run's accepted count is the real number.

## Firecrawl collection + 144-candidate run

Firecrawl run 48853807518 scraped all 8 fixed sources (`retrieved_via:
firecrawl`); `knowledge.jsonl` provenance updated accordingly. Raw extracts
stay in CI artifacts only; committed knowledge records are original summaries.

Curriculum run 48853684694 (144 candidates, 14 families): **53 accepted**,
25 template_quota, 64 judge_disagreement, 1 review_failed, 1 duplicate_code,
**0 deterministic_failed**. Accepted grew 34 → 53 with the new families
(bfs/dfs 7+7 accepted). Dot-product (0/8) and gradient-descent (1/8) were
judge-starved; a human spot-check of their contact sheets
(`dot-product-01`: products 4/10/18 → sum 32; `gradient-descent-01`:
−1 → 1 → 2 → 5/2 toward target 3) confirms both are correct, readable, and
misjudged — they remain quarantined from SFT until an adjudication policy
(human override with recorded rationale) is adopted. No judge loosening.

Data status for training: 53 verified rows are trainable now (pilot-plus
scale, up from v0's 37). The 1,500-row target still requires a Nebius batch
round over the knowledge corpus plus human adjudication of quarantined rows.

## Scale-up run: 294 candidates + Nebius batch (48855922731 / 48855931381)

Deterministic expansion doubled every family's cases (fresh inputs) plus
circle-template alternates for dot-product, gradient-descent, and
function-composition: **294 candidates, 14 families**.

Curriculum export (quota 4): **64 accepted**, 82 template_quota,
146 judge_disagreement, 1 review_failed, 1 duplicate_code,
**0 deterministic_failed**. Re-exporting the identical evidence at other
quota values: quota 8 → **100 accepted**; unlimited → **146 accepted**
(all deterministic-verified and first-judge-passed). The quota is a
diversity guardrail, not a correctness gate.

**Adjudication:** none of the four candidate second-judge models
(Qwen2.5-VL-72B, MiniCPM-V-4_5, Qwen3.5-397B, Kimi-K2.6) calibrated on
Nebius, so 0 of 146 disagreements were overturned (report in artifact).
`google/gemma-3-27b-it` remains the only calibrating vision judge.
Human spot-audit of contact sheets (dot-product, gradient-descent,
selection-sort, queue rows) found all sampled disagreements visually
correct — the judge, not the data, is the bottleneck — but rows stay
quarantined absent per-row adjudication.

**Nebius batch (staged, not in SFT):** 24 briefs → 18 generated
(6 structural failures), 18/18 rendered in the sandbox, **7/18 passed all
four judge fields**; failures include genuinely wrong selection-sort and
gradient-descent implementations (correctly rejected). All 18 remain
`source_review_pending` until Nebius output-use terms are confirmed.

## Final freeze: 1,631 candidates → 371 training rows (2026-12-12)

Full-scale run 48858378051 (1,631 candidates, step-aligned frames):
776 first-judge passes, 843 disagreements, **0 deterministic failures**.
Nebius catalog probe (run 48874306622) found the real vision models; the
adjudication run 48874775374 calibrated `moonshotai/Kimi-K3.1-Pro` on both
anchors and **overturned 761 of 843 disagreements** (16 judge errors,
~66 genuine double-disagreements remain excluded).

Frozen export in `dataset-v1/` at template quota 16: **371 accepted rows**
(1,158 quota-held, 82 double-disagreement, 19 duplicate_code, 1
review_failed), 14 families, manifest-pinned (`train_sha256
b33ceb73…`). The 12-prompt benchmark stays held out. Publish with the
**Publish frozen dataset** workflow (needs `HF_TOKEN` secret), then run the
Halo job with `VG_DATASET=sundaram2021/visualgemma-sft-v1` and
`VG_DATA_REVISION` set to the published revision; `dataset-v1/training/sft.yaml`
carries the all-in config (186 steps ≈ 2 epochs at effective batch 4).

Nebius-generated rows (7 judge-passed of 24 briefs) remain staged out of
this freeze pending output-use terms confirmation.

## Tests

`tests/test_quality_gates.py` (13 tests): every curriculum row recomputes;
narration/caption corruption is caught; template hashing/quota; pilot export
still reproduces 4 accepted; eval parsing/denylist.
