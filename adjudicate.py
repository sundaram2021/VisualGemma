"""Second-judge adjudication of judge_disagreement rows.

A row is adjudicable only when the deterministic verifier passes it but the
first VLM judge vetoed it. A DIFFERENT vision model (preference order below,
calibrated on the same two anchors) re-reviews those rows from the same
contact sheets. If the adjudicator passes all four fields, its verdict
replaces the first judge's in the merged reviews file with provenance
(adjudicated_by / original_judge_model). Everything else is untouched, and
the deterministic + template gates in pipeline.py still apply downstream.

If no adjudicator calibrates, the original reviews are copied through
unchanged (exit 0): disagreements simply stay quarantined.
"""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from judge_curriculum import FIELDS, request_review
from pipeline import index, read_jsonl, write_jsonl
from verify_curriculum import verify_row

# Verified against the Nebius /v1/models catalog (run 48874306622):
# the earlier VL/Kimi-K2.6 IDs return HTTP 404 on this endpoint.
ADJUDICATORS = (
    "nvidia/Nemotron-3.5-Super-VL",
    "moonshotai/Kimi-K3",
    "moonshotai/Kimi-K3.1-Pro",
)
ANCHORS = [
    ("coin-relative-frequency",
     "After four flips there are zero heads. After eight flips there are seven heads."),
    ("stack-push-pop",
     "Push A, then B, then C. Pop removes A, the first item pushed. B and C remain."),
]


def calibrate(model, key, rows, renders, render_dir):
    for anchor_id, wrong_narration in ANCHORS:
        anchor = rows[anchor_id]
        receipt = renders[anchor["id"]]
        image = (render_dir / anchor["id"] / "contact.jpg").read_bytes()
        positive = request_review(model, key, anchor, receipt, image)
        negative = request_review(model, key, dict(anchor, narration=wrong_narration), receipt, image)
        if not all(positive[f] for f in FIELDS):
            return False
        if negative["correctness"] and negative["narration_alignment"]:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--render-dir", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    key = os.environ.get("NEBIUS_API_KEY")
    if not key:
        parser.error("NEBIUS_API_KEY is required")
    rows = index(read_jsonl(args.candidates), "id")
    renders = index(read_jsonl(args.render_dir / "renders.jsonl"), "id")
    reviews = {r["id"]: r for r in read_jsonl(args.reviews)}
    args.out.mkdir(parents=True, exist_ok=True)

    queue = []
    for row_id, row in rows.items():
        verdict = reviews.get(row_id, {})
        if any(verdict.get(f) is False for f in FIELDS) and verify_row(row)[0] is True \
                and renders.get(row_id, {}).get("success") is True:
            queue.append(row_id)
    print(f"adjudication queue: {len(queue)} rows", flush=True)

    model_used = None
    report = {"queue": len(queue), "model": None, "accepted": 0, "errors": 0, "attempts": {}}
    if queue:
        for model in ADJUDICATORS:
            if any(reviews[i].get('judge_model') == model for i in queue):
                continue
            try:
                calibrated = calibrate(model, key, rows, renders, args.render_dir)
                report["attempts"][model] = "calibrated" if calibrated else "calibration_failed"
                if calibrated:
                    model_used = model
                    break
            except Exception as error:  # recorded, not swallowed silently
                report["attempts"][model] = f"error:{type(error).__name__}:{error}"[:200]
    if model_used:
        report["model"] = model_used

        def review(row_id):
            row, render = rows[row_id], renders[row_id]
            image = (args.render_dir / row_id / "contact.jpg").read_bytes()
            for _attempt in range(2):
                try:
                    return row_id, request_review(model_used, key, row, render, image)
                except ValueError:
                    continue
            return row_id, None

        with ThreadPoolExecutor(max_workers=8) as pool:
            for row_id, verdict in pool.map(review, sorted(queue)):
                if verdict is None:
                    report["errors"] += 1
                    continue
                if all(verdict[f] for f in FIELDS):
                    original = reviews[row_id]
                    reviews[row_id] = {**original, **verdict, "judge_model": model_used,
                                       "adjudicated_by": model_used,
                                       "original_judge_model": original.get("judge_model")}
                    report["accepted"] += 1
    merged = [reviews[r["id"]] for r in rows.values() if r["id"] in reviews]
    write_jsonl(args.out / "reviews-merged.jsonl", merged)
    (args.out / "adjudication-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
