# VisualGemma Studio

[![The Moon Game: conditional probability at the night market](demos/moon-game-cover.jpg)](https://raw.githubusercontent.com/sundaram2021/VisualGemma/main/demos/moon-game.mp4)

**The Moon Game** · [Watch the film](https://raw.githubusercontent.com/sundaram2021/VisualGemma/main/demos/moon-game.mp4) · [Scene gallery](demos/moon-game-preview.jpg) · [English captions](demos/moon-game.srt) · [Earlier diagram version](demos/two-draws.mp4)

[Watch Two Draws](https://raw.githubusercontent.com/sundaram2021/VisualGemma/main/demos/two-draws.mp4) · [Scene gallery](demos/two-draws-preview.jpg) · [V6 results](pilot-run/v6.md)

From the repository root, install dependencies in a virtual environment, then start the local studio:

```sh
python -m pip install -r studio-requirements.txt
gh release download model-files-v1.0 -R thewh1teagle/kokoro-onnx -p kokoro-v1.0.int8.onnx -p voices-v1.0.bin -D build --skip-existing
python studio.py
```

Open http://127.0.0.1:8000. Choose a prompt, inspect its storyboard, edit scene JSON if desired and render. Choose Diagram lesson for fast paper-style renders or Cinematic film for the illustrated host-and-props renderer used by demos/moon-game.mp4 and demos/route-demo.mp4. Edited content is user-authored; the studio checks structure, not the truth of your edits. MP4 and SRT downloads use local storage. Use a single server process.

Local mode supports built-in examples, the two-draw prompt pattern, simple binary and fraction requests, or explicit programs such as `{"op":"rate","args":[42,6,11]}`. All 18 operations have short diagram support. Two-color draws with 1–5 objects of each color use an extended 24-scene template. For live model extraction set `VG_LOCAL_V6=1` with CUDA, PyTorch, PEFT, regex, Transformers 5.26 and private adapter access. The default probability example uses recorded V6 output with an explicit rule correction. See [the protocol](v5_protocol.py) for operation definitions. For optional end-to-end tests install Playwright, run `python -m playwright install chromium --only-shell` and `python studio_smoke.py`.

**V5:** [Watch the backpack discount lesson](https://raw.githubusercontent.com/sundaram2021/VisualGemma/main/demos/backpack-discount.mp4) · [Prompt, response and reproduction](demos/README.md) · [Paired reasoning results](pilot-run/v5.md)

**Demo:** [How binary counts — 5:38](demos/how-binary-counts.mp4) · [Preview and reproduction](demos/README.md) · [V4 evaluation](pilot-run/grounded-v4.md)

This pilot covers one task: turning a math or computer science prompt into a short Manim scene with a written narration. It includes four original candidates, four benchmark prompts with answer checks, a source registry, and an audit and export script.

## Included run

`pilot-run/` contains the clips, render receipts, review decisions, and export from the final local run. The review used representative frames at key points, the scene code, and the narration scripts. To reproduce the included export without rendering again:

```sh
python pipeline.py --renders pilot-run/renders.jsonl --reviews pilot-run/reviews.jsonl --out build
```

## Run the audit

With Python 3.11 or newer, from this directory:

```sh
python pipeline.py --out build
```

The audit writes `build/audit.jsonl`, `build/summary.json`, `build/benchmark.jsonl`, and `build/sft.jsonl`. An empty SFT file means no rows have passed all gates. The default run deliberately supplies no render or review evidence.

The audit checks source approval, registered training families, overlap with benchmark IDs and normalized (data-stripped) near-duplicate benchmark prompts, Python compilation, named scene classes, and exact AST duplicates among otherwise accepted scenes. Curriculum rows additionally face an independent deterministic recomputation gate (`verify_curriculum.py`): a failed trace is rejected even if the judge passed it, and a correct trace vetoed by the judge is quarantined as `judge_disagreement` rather than discarded. At most `--max-per-template` (default 4) accepted rows per (family, code skeleton) enter SFT. A render must have a video stream, a duration within 20% of the target (minimum tolerance one second), and manual quality review before export. The row hash ties evidence to the exact candidate. The video hash ties the review to the exact render. See [quality gates v1](pilot-run/quality-gates-v1.md).

## Render the bundled originals

Install Manim Community 0.19.0 and make FFprobe available on PATH. Follow the [Manim installation guide](https://docs.manim.community/en/stable/installation.html) for native dependencies. Use the local helper only with the four trusted, bundled examples. Render generated or third-party Python in a separate sandbox without network, credentials, or access to your working directory.

```sh
python render_pilot.py --out pilot-render
```

The helper creates four MP4s and a `renders.jsonl` evidence file. Use a new output directory for each run.

Watch each video and check concept correctness, readability and layout, the quality of the teaching sequence, and whether the written narration follows the animation events. Record one JSON object per candidate in `reviews.jsonl` with `id`, `fingerprint`, and `video_sha256` copied from the render receipt and four boolean decisions: `correctness`, `layout`, `pedagogy`, and `narration_alignment`. Review narration as a script. These clips are silent.

```sh
python pipeline.py --renders pilot-render/renders.jsonl --reviews reviews.jsonl --out reviewed-build
```

The SFT export uses a two-message `messages` record. The user message is the prompt and the assistant message contains JSON with the Manim class, target duration, narration, and source code. Adapt and smoke-test this export against the pinned Halo loader before a training run.

## Add a batch

1. Keep the four benchmark families in the eval split. Near-duplicate detection and concept-family assignment need reviewer judgment. The starter only checks exact ASTs and normalized benchmark prompts.
2. Register each source after reviewing its provenance, training terms, redistribution terms, and attribution requirements. Only sources marked `approved` enter training. `sources.jsonl` records initial decisions for the public datasets examined.
3. Generate a small batch in the same candidate schema and render it in isolation. Assemble render evidence with the same schema and review the clips before exporting.
4. Keep benchmark prompts and reference checks out of teacher generation. Four prompts are enough to exercise the split and evaluation workflow. Expand the held-out suite before making performance claims.

## Run the Firecrawl and Nebius pilot

`knowledge.jsonl` contains original fact summaries with links to references collected through Firecrawl. `briefs.jsonl` has four new training prompts and their expected answers. Only the training families enter the generation request. The generator sends the original prompts, factual summaries and checks to Nebius. The downloaded pages stay out of the repository and the request payload.

```sh
python generate.py --dry-run
python generate.py --out build/nebius-pilot
```

Set `NEBIUS_API_KEY` in your shell or as a GitHub Actions repository secret. The [Nebius data pilot workflow](../../actions/workflows/nebius-pilot.yml) defaults to a dry run. Turn off the dry-run input for a live run. It makes at most four requests and stores staged candidates and failures as workflow artifacts.

The generated Python goes through static checks. The workflow does not execute it. The `nebius-pilot` source registry entry remains pending until the selected model's output-use terms are checked. After that, an isolated render and a quality review are required for export. DPO remains a separate follow-up stage.

The [first live batch review](pilot-run/nebius-first-review.md) records why all four generated candidates were held back from training. Subsequent generation checks reject overlong narration and accidental control characters in Python string literals.

## Curriculum and Halo training

`build_curriculum.py` expands the pilot into 68 original lesson candidates across eight training concept families. The twelve benchmark prompts cover four separate families. The curriculum scripts render clips and sample four frames per clip. The Nebius judge must pass a known-good and a deliberately wrong narration control before reviewing the batch.

The [curriculum workflow](https://github.com/sundaram2021/VisualGemma/actions/workflows/curriculum.yml) renders in an offline Manim container, screens the clips with Nebius, and exports the passing conversations. It records per-row render evidence and judgments with candidate and video hashes.

[The private SFT dataset](https://huggingface.co/datasets/sundaram2021/visualgemma-sft-v0) holds the frozen release and audit evidence. `training/train_visualgemma.py` checks the pinned data against its manifest and the Gemma chat template, then uses Halo for completion-only LoRA SFT. The first GPU run is a 20-step pilot. The held-out prompts are reserved for subsequent evaluation of the base model and adapter.

The [curriculum v0 audit](pilot-run/curriculum-v0.md) records the frozen dataset revision, eligibility counts, and first training job.

## Evaluate base vs adapter on the held-out benchmark

`evaluate.py` requires one first attempt per arm and benchmark prompt. Each eligible scene renders in a separate offline Docker container. The primary endpoint requires a render within the duration tolerance and all four checks from the same calibrated judge. Invalid outputs count against the full denominator. Missing or mismatched evidence stops scoring.

```sh
python3 evaluate.py --dry-run   # 12 prompts x 2 arms manifest
```

Dispatch **Evaluate held-out generations** with the pinned HF generations commit. The default reuses the 24 saved v1 attempts. The workflow publishes aggregate and per-prompt outcomes, without exporting private completions. The raw user prompts do not request JSON, so results measure adherence to the learned output format as well as animation quality.

### Reproduce the v1 label audit

```sh
python audit_labels.py
gh run download 48858378051 -n curriculum-audit -D build-review-source
gh run download 48874775374 -n adjudication-evidence -D build-review-final
python audit_labels.py --evidence build-review-source build-review-final build-screened
```

Use fresh output directories. The evidence step requires the original Actions artifacts. It writes a per-row review ledger and a provisional subset. Of 371 v1 rows, 201 had conflicting judge decisions, three lacked deterministic checks and six triggered geometry or narration flags. The categories overlap; 162 remained after screening. Two code templates account for 336 of the original 371 rows. Static checks cannot establish visual accuracy. Future exports quarantine disputed decisions pending review.

Quality gates (verifier, template quota, judge calibration, unit tests) run in CI via the **Quality gates** workflow on every push.
