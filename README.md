# VisualGemma data pilot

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

The audit checks source approval, registered training families, overlap with benchmark IDs and exact normalized benchmark prompts, Python compilation, named scene classes, and exact AST duplicates among otherwise accepted scenes. A render must have a video stream, a duration within 20% of the target (minimum tolerance one second), and manual quality review before export. The row hash ties evidence to the exact candidate. The video hash ties the review to the exact render.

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
