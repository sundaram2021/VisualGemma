"""Review source and eight sampled video frames with a Nebius vision model."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import base64
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from generate import ENDPOINT
from pipeline import digest, index, read_jsonl, write_jsonl

FIELDS = ("correctness", "layout", "pedagogy", "narration_alignment")
MODELS = (
    "Qwen/Qwen3.5-397B-A17B",
    "moonshotai/Kimi-K2.6",
    "google/gemma-3-27b-it",
    "openbmb/MiniCPM-V-4_5",
    "Qwen/Qwen2.5-VL-72B-Instruct",
)
RUBRIC = """Review a short educational animation for inclusion in a training set.
The image is a 4-by-2 grid of eight frames in chronological reading order (left to right, top row first). Use both image and source.
Review correctness against the prompt and reference checks. Check that visual states and answer match.
Review layout for readable, unclipped, non-overlapping elements in stable frames. Ignore partial opacity during transitions.
Review pedagogy for a readable sequence of instructional states. Review narration_alignment for whether the spoken script describes the visual events in their order or accurately summarizes them. Estimate reading pace for the clip duration.
Return exactly one JSON object: correctness, layout, pedagogy, narration_alignment as booleans, and notes as a short string explaining any concrete failure. No code fences. When uncertain about a required answer, mark correctness false.
"""


def request_review(model, key, row, receipt, image):
    for attempt in range(4):
        try:
            return _request_review(model,key,row,receipt,image)
        except ValueError as exc:
            if attempt == 3 or str(exc) not in {f'Nebius review HTTP {n}' for n in (429,500,502,503,504,529)}:
                raise
            time.sleep(5 * 2**attempt)


def _request_review(model, key, row, receipt, image):
    data = json.dumps({
        "prompt": row["prompt"], "narration": row["narration"], "code": row["code"],
        "reference_checks": row.get("checks", []), "duration_seconds": receipt["duration_seconds"],
    }, ensure_ascii=False)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": RUBRIC},
            {"role": "user", "content": [
                {"type": "text", "text": data},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(image).decode()}},
            ]},
        ],
        "temperature": 0.1,
        "max_tokens": 8192 if receipt.get('film') else 4096,
    }
    if model.startswith("Qwen/Qwen3.5"):
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    request = Request(ENDPOINT, data=json.dumps(payload).encode(), method="POST",
                      headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=160 if receipt.get('film') else 90) as response:
            result = json.loads(response.read(500_000))
        content = result["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise ValueError("no judge reply")
        content = content.strip().removeprefix("```json").removesuffix("```").strip()
        judgment = json.loads(content)
        if not isinstance(judgment, dict) or any(type(judgment.get(field)) is not bool for field in FIELDS):
            raise ValueError("judge reply has missing or invalid verdicts")
        if not isinstance(judgment.get("notes"), str):
            raise ValueError("judge reply has no notes")
        return {field: judgment[field] for field in (*FIELDS, "notes")}
    except HTTPError as error:
        raise ValueError(f"Nebius review HTTP {error.code}") from None
    except (URLError, TimeoutError, KeyError, IndexError, TypeError, json.JSONDecodeError):
        raise ValueError("invalid or incomplete Nebius review") from None


def available_models(key):
    request = Request(ENDPOINT.rsplit("/", 2)[0] + "/models", headers={"Authorization": f"Bearer {key}"})
    try:
        with urlopen(request, timeout=20) as response:
            ids = {item["id"] for item in json.load(response)["data"]}
        return [model for model in MODELS if model in ids] or list(MODELS)
    except (OSError, ValueError, KeyError, TypeError):
        return list(MODELS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--render-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    key = os.environ.get("NEBIUS_API_KEY")
    if not key:
        parser.error("NEBIUS_API_KEY is required")
    rows = index(read_jsonl(args.candidates), "id")
    renders = index(read_jsonl(args.render_dir / "renders.jsonl"), "id")
    ready = [row for row in rows.values() if renders[row["id"]]["success"] is True]
    args.out.mkdir(parents=True, exist_ok=False)
    if not ready:
        parser.error("no usable renders")
    # Two anchors: a 2-state scene and a multi-step stack scene. A judge must
    # pass ALL FOUR fields on both positives (layout/pedagogy included, which
    # v0 never calibrated) and must reject both wrong-narration negatives.
    anchors = [
        ("coin-relative-frequency",
         "After four flips there are zero heads. After eight flips there are seven heads."),
        ("stack-push-pop",
         "Push A, then B, then C. Pop removes A, the first item pushed. B and C remain."),
    ]
    controls = {}
    for model in available_models(key):
        try:
            entry, calibrated = {}, True
            for anchor_id, wrong_narration in anchors:
                anchor = rows[anchor_id]
                receipt = renders[anchor["id"]]
                image = (args.render_dir / anchor["id"] / "contact.jpg").read_bytes()
                positive = request_review(model, key, anchor, receipt, image)
                negative = request_review(model, key, dict(anchor, narration=wrong_narration), receipt, image)
                entry[anchor_id] = {"positive": positive, "negative": negative}
                calibrated &= all(positive[field] for field in FIELDS) and not (
                    negative["correctness"] and negative["narration_alignment"]
                )
            controls[model] = entry
            if calibrated:
                break
        except ValueError as error:
            controls[model] = {"error": str(error)}
    else:
        (args.out / "controls.json").write_text(json.dumps(controls, indent=2))
        parser.error("no Nebius vision judge passed the controls")
    (args.out / "controls.json").write_text(json.dumps(controls, indent=2))
    print(f"Calibrated judge: {model}", flush=True)

    def review(row):
        render = renders[row["id"]]
        metadata = {"id": row["id"], "fingerprint": digest(row), "video_sha256": render["video_sha256"],
                    "judge_model": model, "evidence": "source, narration and eight frames"}
        image_data = (args.render_dir / row["id"] / "contact.jpg").read_bytes()
        for attempt in range(2):
            try:
                verdict = request_review(model, key, row, render, image_data)
                return {**metadata, **verdict}
            except ValueError as error:
                if attempt == 1:
                    return {**metadata, "error": str(error)}

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(review, ready))
    valid = [row for row in results if "error" not in row]
    write_jsonl(args.out / "reviews.jsonl", valid)
    write_jsonl(args.out / "review-errors.jsonl", [row for row in results if "error" in row])
    print(json.dumps({"judge_model": model, "reviewed": len(valid), "errors": len(results) - len(valid),
                      "all_checks_passed": sum(all(row[field] for field in FIELDS) for row in valid)}))


if __name__ == "__main__":
    main()
