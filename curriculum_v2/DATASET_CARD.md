# VisualGemma v2 — screened short-scene corpus

This local candidate release contains 1,500 conversational tasks on 480 original lessons. The 300 validation tasks cover 96 different lessons from six separate families. The previous 12-prompt benchmark is evaluation-only. Load only `train.jsonl` for SFT, using `messages` and completion-only masking. Keep lesson IDs together for any future splits. Do not concatenate this dataset with earlier exports without a fresh overlap audit.

The six domains are algebra, calculus, computer science, geometry, number and arithmetic, and descriptive statistics. Each family uses authored procedural diagrams with parameter variants. Task counts are not counts of independent examples. The scenes share a simple three-beat reveal style. Validation tests unseen families, not arbitrary long-form generalization.

## Evidence and limits

* `labels.jsonl` links each lesson to its question, reference answer, split, content fingerprint, renderer version, video digest, sheet digest, measured duration and three hold times. `sheets` contains three sampled frames per lesson. Videos are temporary and can be regenerated.
* Prompt-based numerical checks and render checks are automated. The renderer checks frame bounds, text-box collisions and answer presence at stable states. It samples the rendered video at 3, 8 and 13 seconds for visual changes. It does not guarantee semantic correctness or readability throughout transitions.
* Timing targets are written five-second cues, not measured synthesized speech. Continuation tasks complete a scene. Storyboards are short plans. Repair tasks use deliberate Python syntax faults with checked patches. Layout tasks use analytic constraints on deliberately shifted titles. These are not human preference labels.
* `content_tokens` measures the user and assistant text with the pinned Gemma tokenizer, before chat formatting. Verify the fully formatted token lengths before training. Keep the existing v1 job configuration separate.
* No external prose, previous disputed examples, teacher-written programs or benchmark solutions were imported. No full independent vision or human review is claimed.

## Reproduction from the repository root

Use the project's Manim CE 0.19.0 Docker image (`visualgemma-render:0.19.0`), Python 3.11+, Pillow, `huggingface_hub` and `tokenizers`. Run `python render_v2.py`, then `python prepare_v2.py --out build/dataset-v2`, then `python audit_v2.py build/dataset-v2`. Use a fresh output directory. The SHA-256 digests in `manifest.json` cover the exact exported JSONL files.
