"""Validate VisualGemma candidates and export reviewed scene examples."""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ID_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def read_jsonl(path):
    rows = []
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("expected a JSON object")
            except ValueError as error:
                raise ValueError(f"{path}:{number}: {error}") from error
            rows.append(row)
    return rows


def write_jsonl(path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def digest(record):
    encoded = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def index(rows, field):
    result = {}
    for row in rows:
        key = row.get(field)
        if not isinstance(key, str) or not key.strip() or key in result:
            raise ValueError(f"missing or duplicate {field}: {key!r}")
        result[key] = row
    return result


def check_candidate(row, splits, sources):
    for field in ("id", "family", "source_id", "prompt", "narration", "scene", "code"):
        if not isinstance(row.get(field), str) or not row[field].strip():
            return "invalid_" + field, None
    if not ID_PATTERN.fullmatch(row["id"]):
        return "invalid_id", None
    if splits.get(row["family"], {}).get("split") != "train":
        return "family_outside_train", None
    if sources.get(row["source_id"], {}).get("status") != "approved":
        return "source_review_pending", None
    duration = row.get("target_seconds")
    if type(duration) not in (int, float) or not 1 <= duration <= 120:
        return "invalid_target_seconds", None
    if len(row["code"]) > 30_000:
        return "code_too_long", None
    try:
        tree = ast.parse(row["code"])
        compile(tree, "<candidate>", "exec")
    except (SyntaxError, ValueError, RecursionError):
        return "invalid_python", None
    if not any(isinstance(node, ast.ClassDef) and node.name == row["scene"] for node in tree.body):
        return "missing_scene_class", None
    return None, hashlib.sha256(ast.dump(tree).encode()).hexdigest()


def quality_status(row, fingerprint, render, review):
    if render.get("fingerprint") != fingerprint or render.get("success") is not True:
        return "render_pending"
    duration = render.get("duration_seconds")
    target = row["target_seconds"]
    if type(duration) not in (int, float) or not 0 < duration <= target + max(1, target * 0.2):
        return "duration_out_of_range"
    if duration < target - max(1, target * 0.2):
        return "duration_out_of_range"
    if review.get("fingerprint") != fingerprint or review.get("video_sha256") != render.get("video_sha256"):
        return "review_pending"
    if not isinstance(render.get("video_sha256"), str) or not re.fullmatch("[a-f0-9]{64}", render["video_sha256"]):
        return "render_pending"
    decisions = [review.get(field) for field in ("correctness", "layout", "pedagogy", "narration_alignment")]
    if any(decision is False for decision in decisions):
        return "review_failed"
    if not all(decision is True for decision in decisions):
        return "review_pending"
    return "accepted"


def build(args):
    input_paths = [args.candidates, args.splits, args.sources, args.benchmark, args.renders, args.reviews]
    outputs = ("audit.jsonl", "sft.jsonl", "benchmark.jsonl", "summary.json")
    output_paths = {(args.out / name).resolve() for name in outputs}
    if output_paths & {path.resolve() for path in input_paths if path is not None}:
        raise ValueError("an output would overwrite an input file")
    rows = index(read_jsonl(args.candidates), "id")
    splits = index(read_jsonl(args.splits), "family")
    sources = index(read_jsonl(args.sources), "source_id")
    benchmark = index(read_jsonl(args.benchmark), "id")
    if set(rows) & set(benchmark):
        raise ValueError("candidate and benchmark IDs overlap")
    if any(row.get("split") not in ("train", "eval") for row in splits.values()):
        raise ValueError("split registry must use train or eval")
    for row in benchmark.values():
        family = row.get("family")
        prompt = row.get("prompt")
        if not isinstance(family, str) or splits.get(family, {}).get("split") != "eval":
            raise ValueError(f"benchmark family is outside eval: {family!r}")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f"benchmark prompt is missing: {row['id']}")
    benchmark_prompts = {" ".join(row["prompt"].casefold().split()) for row in benchmark.values()}
    renders = index(read_jsonl(args.renders), "id") if args.renders else {}
    reviews = index(read_jsonl(args.reviews), "id") if args.reviews else {}
    evidence_orphans = (set(renders) | set(reviews)) - set(rows)
    if evidence_orphans:
        raise ValueError(f"evidence contains unknown IDs: {', '.join(sorted(evidence_orphans))}")

    audit, training = [], []
    seen_code = set()
    for row_id, row in sorted(rows.items()):
        fingerprint = digest(row)
        status, code_hash = check_candidate(row, splits, sources)
        if status is None:
            normalized_prompt = " ".join(row["prompt"].casefold().split())
            if normalized_prompt in benchmark_prompts:
                status = "benchmark_prompt_overlap"
            else:
                status = quality_status(row, fingerprint, renders.get(row_id, {}), reviews.get(row_id, {}))
                if status == "accepted":
                    if code_hash in seen_code:
                        status = "duplicate_code"
                    else:
                        seen_code.add(code_hash)
        audit.append({"id": row_id, "fingerprint": fingerprint, "status": status})
        if status == "accepted":
            completion = {key: row[key] for key in ("scene", "target_seconds", "narration", "code")}
            training.append({"messages": [
                {"role": "user", "content": row["prompt"]},
                {"role": "assistant", "content": json.dumps(completion, ensure_ascii=False)},
            ]})

    args.out.mkdir(parents=True, exist_ok=True)
    write_jsonl(args.out / "audit.jsonl", audit)
    write_jsonl(args.out / "sft.jsonl", training)
    write_jsonl(args.out / "benchmark.jsonl", benchmark.values())
    summary = {"candidates": len(rows), "benchmark": len(benchmark), "status": dict(Counter(row["status"] for row in audit))}
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidates", "benchmark", "splits", "sources"):
        parser.add_argument(f"--{name}", type=Path, default=root / f"{name}.jsonl")
    for name in ("renders", "reviews"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    try:
        build(parser.parse_args())
    except (ValueError, OSError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
