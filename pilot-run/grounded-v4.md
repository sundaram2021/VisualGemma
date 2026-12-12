# VisualGemma V4: executable reasoning pilot

**Decision:** prefer SFT for further development. DPO gave no additional strict successes. Neither checkpoint meets the release goal.

## Protocol

`fresh.jsonl` and the operator implementations were developed in parallel, then frozen together before training (`11a9aa9`). One matching training program was excluded. The 20 questions include eight familiar operations with new inputs and twelve questions about four operations with no V4 training examples. These are small internal tests, not a population estimate. The original 12 questions are reported separately because prior development used them.

Each arm received the same operation specification and question, with greedy decoding and a 384-token output budget. The model selects an operation, extracts arguments and emits a trace. Bounded Python solvers supply the calculations, storyboard, speech text and Manim graphics. A valid call can therefore produce a render even when the model's trace is wrong. This experiment measures that hybrid system; V3's free-form plans are not a controlled baseline for it.

- Exact inputs: operation and argument list equal the reference, including ordering. Exact trace: additionally, the raw trace equals the solver result. Equivalent alternate representations can fail this strict check.
- Visual approval requires duration compliance and both calibrated judges (Kimi K3.1 Pro and Gemma 3 27B) to approve correctness, layout, teaching sequence and written narration against reference checks. Eight frames are sampled; identical scenes for the same question share a verdict. There is no speech synthesis or continuous video inspection.
- Assisted pass: visual approval and, on fresh questions, exact inputs. Strict pass also requires an uncorrected trace. The legacy set has no typed reference inputs, so legacy strict requires self-consistency plus dual visual approval. Invalid calls count against each denominator.

## Results

| Set | Arm | Rendered | Exact inputs | Exact trace | Strict | Assisted |
|---|---|---:|---:|---:|---:|---:|
| Familiar / 8 | Base | 1 | 1 | 0 | 0 | 1 |
| Familiar / 8 | SFT | 8 | 7 | 6 | 3 | 4 |
| Familiar / 8 | SFT + DPO | 8 | 7 | 6 | 3 | 4 |
| Transfer / 12 | Base | 5 | 4 | 0 | 0 | 3 |
| Transfer / 12 | SFT | 5 | 3 | 0 | 0 | 0 |
| Transfer / 12 | SFT + DPO | 4 | 3 | 0 | 0 | 0 |
| Legacy / 12 | Base | 5 | — | — | 1 | 2 |
| Legacy / 12 | SFT | 8 | — | — | 1 | 2 |
| Legacy / 12 | SFT + DPO | 7 | — | — | 1 | 2 |

Strict fresh passes on both trained arms: fresh-05, fresh-06, fresh-08. The calculator also recovered fresh-07. Three exact SFT traces (fresh-02 through fresh-04) failed dual visual review. On transfer, the assisted system regressed from three passes to zero. No incomplete votes in the reported results.

## Provenance

All HF repositories below are under `sundaram2021`. All GitHub run IDs refer to `sundaram2021/VisualGemma`.

- [Data run](https://github.com/sundaram2021/VisualGemma/actions/runs/48985975062): `visualgemma-grounded-v4` at `23b18f207e81cdf9e53f04b717f7cf22a52cd8d8`. 110/143 passed; 94 training lessons, 16 validation. Solve and repair views give 188 SFT conversations. The 94 preference negatives change one intermediate result, checked by execution. They are synthetic, not mined from natural model failures.
- [SFT](https://github.com/sundaram2021/VisualGemma/actions/runs/48987674130): `visualgemma-gemma4-e4b-v4-sft` at `15ce421228fd5205a4874f584e1203bbaee2823c`. Selected step 94, validation loss 0.005717 on familiar templates.
- [DPO](https://github.com/sundaram2021/VisualGemma/actions/runs/48989354267): `visualgemma-gemma4-e4b-v4-sft-dpo` at `2863b39da4200a357801c7629457962741fe529b`. One epoch, 24 updates, training loss 0.6912. Merge the pinned SFT adapter into BF16 Gemma before loading the DPO adapter.
- [96 generations](https://github.com/sundaram2021/VisualGemma/actions/runs/48989945677): `visualgemma-v4-attempts` at `34c94d4cb52a6ba40a894d35937580873dcd8fc6`. SHA-256 of attempts.jsonl: `edad62d071a0fef8a2cc93c523cae32da9d6a8f1862567eef0d5e386ff1ad012`.
- [Scoring](https://github.com/sundaram2021/VisualGemma/actions/runs/48990885388): download `grounded-scores` for per-prompt results. To repeat with the saved attempts, dispatch `v4-score.yml` with their revision above. Vision-model judgments may vary on rerun. Code used: `f917632`.
