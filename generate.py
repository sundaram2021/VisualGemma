"""Generate a bounded batch of Manim candidates without executing their code."""
import argparse
import ast
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pipeline import ID_PATTERN, check_candidate, index, read_jsonl, write_jsonl


ENDPOINT = "https://api.tokenfactory.nebius.com/v1/chat/completions"
MODEL = "Qwen/Qwen3-30B-A3B-Instruct-2507"
SOURCE = "nebius-pilot"
MAX_RESPONSE_BYTES = 512_000
SYSTEM_PROMPT = """Write one original educational animation for Manim Community 0.19.0.
Return only a JSON object with string fields scene, narration and code.
The scene name must be a Python class defined in code and derived from Scene.
Use self-contained Manim code with no external assets, network or file I/O.
Use Text for labels and fractions. Use coordinate-system conversions for plotted points.
Use explicit run_time and wait values, with total scene duration close to 15 seconds.
Write at most 42 words of narration. Follow the visual events in order.
Check all numbers and state transitions against the brief before returning the JSON.
When an object persists across actions, keep it visible instead of recreating its state.
"""


def request_scene(model, api_key, brief, facts):
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({
                "prompt": brief["prompt"],
                "facts": facts,
                "review_checks": brief["checks"],
            }, ensure_ascii=False)},
        ],
        "max_tokens": 2_500,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }
    request = Request(
        ENDPOINT,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=90) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        raise ValueError(f"Nebius returned HTTP {error.code}") from None
    except (URLError, TimeoutError):
        raise ValueError("could not reach Nebius Token Factory") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("Nebius response exceeded the pilot limit")
    try:
        payload = json.loads(raw)
        choice = payload["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("Nebius response did not complete")
        scene = json.loads(choice["message"]["content"])
        if not isinstance(scene, dict):
            raise ValueError("Nebius assistant content was not a JSON object")
        return scene, payload.get("model") or model
    except (KeyError, IndexError, TypeError, AttributeError, json.JSONDecodeError):
        raise ValueError("Nebius response did not contain a scene JSON object") from None


def check_generated_details(row):
    if len(row["narration"].split()) > 42:
        raise ValueError("narration_exceeds_42_words")
    tree = ast.parse(row["code"])
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if any(ord(char) < 32 and char not in "\n\t" for char in node.value):
                raise ValueError("control_character_in_python_string")


def load_batch(root, limit):
    knowledge = index(read_jsonl(root / "knowledge.jsonl"), "id")
    splits = index(read_jsonl(root / "splits.jsonl"), "family")
    briefs = index(read_jsonl(root / "briefs.jsonl"), "id")
    batch = []
    for brief in list(briefs.values())[:limit]:
        record = knowledge.get(brief.get("knowledge_id"), {})
        if splits.get(record.get("family"), {}).get("split") != "train":
            raise ValueError(f"{brief['id']}: missing knowledge or train family")
        if not ID_PATTERN.fullmatch(brief["id"]):
            raise ValueError(f"invalid brief ID: {brief['id']}")
        batch.append((brief, record))
    if not batch:
        raise ValueError("no briefs selected")
    return batch, splits


def generate(root, output, model, limit, dry_run):
    batch, splits = load_batch(root, limit)
    if dry_run:
        print(json.dumps({"model": model, "planned_requests": [brief["id"] for brief, _ in batch]}, indent=2))
        return 0

    api_key = os.environ.get("NEBIUS_API_KEY")
    if not api_key:
        raise ValueError("Set NEBIUS_API_KEY before a live generation run.")
    output.mkdir(parents=True, exist_ok=False)
    rows, failures = [], []
    for brief, record in batch:
        try:
            result, returned_model = request_scene(model, api_key, brief, record["facts"])
            row = {
                "id": f"nebius-{brief['id']}",
                "family": record["family"],
                "source_id": SOURCE,
                "knowledge_id": record["id"],
                "brief_id": brief["id"],
                "teacher_model": returned_model,
                "prompt": brief["prompt"],
                "checks": brief["checks"],
                "target_seconds": 15,
                **{field: result.get(field) for field in ("scene", "narration", "code")},
            }
            # Run structural checks in staging. Export still uses the real source registry.
            status, _ = check_candidate(row, splits, {SOURCE: {"status": "approved"}})
            if status:
                raise ValueError(status)
            check_generated_details(row)
            rows.append(row)
        except ValueError as error:
            failures.append({"id": brief["id"], "error": str(error)})
    write_jsonl(output / "candidates.jsonl", rows)
    write_jsonl(output / "failures.jsonl", failures)
    print(json.dumps({"requested": len(batch), "staged": len(rows), "failed": len(failures)}, indent=2))
    return int(not rows)  # partial batches are usable evidence; empty is a failed run


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("build/nebius-pilot"))
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--limit", type=int, choices=range(1, 25), default=4)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        return generate(root, args.out, args.model, args.limit, args.dry_run)
    except (OSError, ValueError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    sys.exit(main())
