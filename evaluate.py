"""Paired held-out evaluation: base Gemma vs VisualGemma adapter.

Stages (each writes evidence; none silently upgrades a failure):
  --dry-run               print the paired manifest (12 prompts x 2 arms)
  --check-generations F   strict JSON parse + AST validity + sandbox denylist
  --render-generations F  Manim render; REFUSED unless VG_IN_SANDBOX=1
                          (run inside the pinned offline container)
  --judge-generations     blind Nebius review of rendered contact sheets
                          (arm identity is never sent to the judge)
  --score                 paired per-prompt report (primary endpoint:
                          rendered AND judge-correct, first attempt, no retries)

Generations are produced on Hugging Face Jobs by training/eval_on_hf.py;
this script never loads model weights itself.
"""
import argparse
import ast
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from pipeline import read_jsonl, write_jsonl

ARMS = ("base", "adapter")
DENY_IMPORTS = {"os", "sys", "subprocess", "socket", "urllib", "pathlib", "shutil",
                "importlib", "requests", "http", "ctypes"}
DENY_NAMES = {"open", "eval", "exec", "compile", "__import__", "input", "globals", "locals"}


def denylist_status(code):
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return "invalid_python"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(alias.name.split(".")[0] in DENY_IMPORTS for alias in node.names):
                return "denied_import"
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in DENY_IMPORTS:
                return "denied_import"
        elif isinstance(node, ast.Name) and node.id in DENY_NAMES:
            return "denied_name_" + node.id
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return "denied_dunder_" + node.attr
    return None


def parse_completion(text):
    """Strictly extract the trained {scene,target_seconds,narration,code} JSON."""
    start = text.find("{")
    if start < 0:
        return None, "no_json_object"
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError:
        return None, "json_decode_failed"
    if not isinstance(value, dict):
        return None, "json_not_object"
    for field in ("scene", "target_seconds", "narration", "code"):
        if field not in value:
            return None, "missing_" + field
    if not isinstance(value["scene"], str) or not isinstance(value["code"], str) \
            or not isinstance(value["narration"], str):
        return None, "field_type_error"
    try:
        tree = ast.parse(value["code"])
    except (SyntaxError, ValueError):
        return dict(value), "invalid_python"
    if not any(isinstance(n, ast.ClassDef) and n.name == value["scene"] for n in tree.body):
        return dict(value), "missing_scene_class"
    return dict(value), denylist_status(value["code"]) or "ok"


def load_generations(path, benchmark):
    rows = read_jsonl(path)
    by_prompt = {row["id"]: row for row in benchmark}
    checked = []
    for row in rows:
        prompt_id = row.get("benchmark_id")
        if prompt_id not in by_prompt:
            raise ValueError(f"generation references unknown benchmark id: {prompt_id!r}")
        if row.get("arm") not in ARMS:
            raise ValueError(f"generation has unknown arm: {row.get('arm')!r}")
        parsed, status = parse_completion(row.get("completion", ""))
        checked.append({**row, "parsed": parsed, "parse_status": status,
                        "prompt": by_prompt[prompt_id]["prompt"],
                        "checks": by_prompt[prompt_id]["checks"]})
    return checked


def dry_run(root):
    benchmark = read_jsonl(root / "benchmark.jsonl")
    manifest = [{"benchmark_id": row["id"], "family": row["family"], "arm": arm}
                for row in benchmark for arm in ARMS]
    print(json.dumps({"prompts": len(benchmark), "arms": list(ARMS),
                      "generations": len(manifest), "decoding": "greedy, max_new_tokens=2048",
                      "primary_endpoint": "rendered AND judge-correct (first attempt)",
                      "manifest": manifest}, indent=2))
    return 0


def check_generations(root, generations_path, out):
    benchmark = read_jsonl(root / "benchmark.jsonl")
    checked = load_generations(generations_path, benchmark)
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "checked.jsonl", checked)
    summary = {}
    for arm in ARMS:
        rows = [r for r in checked if r["arm"] == arm]
        summary[arm] = {"n": len(rows),
                        "parse_ok": sum(r["parse_status"] == "ok" for r in rows),
                        "by_status": {}}
        for r in rows:
            summary[arm]["by_status"][r["parse_status"]] = \
                summary[arm]["by_status"].get(r["parse_status"], 0) + 1
    print(json.dumps(summary, indent=2))
    return 0


def render_generations(root, generations_path, out):
    if os.environ.get("VG_IN_SANDBOX") != "1":
        sys.exit("refused: set VG_IN_SANDBOX=1 only inside the offline render container")
    from manim import __version__
    if __version__ != "0.19.0":
        sys.exit(f"expected Manim 0.19.0, got {__version__}")
    benchmark = read_jsonl(root / "benchmark.jsonl")
    checked = [r for r in load_generations(generations_path, benchmark)
               if r["parse_status"] == "ok"]
    out.mkdir(parents=True, exist_ok=False)
    receipts = []
    for row in checked:
        key = f"{row['arm']}-{row['benchmark_id']}"
        from render_pilot import render_one
        probe_row = {"id": key, "scene": row["parsed"]["scene"], "code": row["parsed"]["code"]}
        receipt = render_one(probe_row, out / key)
        receipts.append({**receipt, "arm": row["arm"], "benchmark_id": row["benchmark_id"]})
    write_jsonl(out / "renders.jsonl", receipts)
    print(json.dumps({"rendered": sum(r["success"] for r in receipts), "total": len(receipts)}))
    return 0


def judge_generations(root, generations_path, render_dir, out):
    key = os.environ.get("NEBIUS_API_KEY")
    if not key:
        sys.exit("NEBIUS_API_KEY is required")
    from judge_curriculum import FIELDS, MODELS, request_review
    benchmark = read_jsonl(root / "benchmark.jsonl")
    checked = {f"{r['arm']}-{r['benchmark_id']}": r
               for r in load_generations(generations_path, benchmark) if r["parse_status"] == "ok"}
    renders = {f"{r['arm']}-{r['benchmark_id']}": r for r in read_jsonl(render_dir / "renders.jsonl")}
    out.mkdir(parents=True, exist_ok=False)
    reviews = []
    for key_id, row in checked.items():
        receipt = renders.get(key_id)
        if not receipt or receipt.get("success") is not True:
            continue
        probe = {"prompt": row["prompt"], "narration": row["parsed"]["narration"],
                 "code": row["parsed"]["code"], "checks": row["checks"]}
        image = (render_dir / key_id / "contact.jpg").read_bytes()
        verdict = None
        for model in MODELS:  # first model that answers; arm identity never sent
            try:
                verdict = request_review(model, key, probe, receipt, image)
                break
            except ValueError:
                continue
        reviews.append({"key": hashlib.sha256(key_id.encode()).hexdigest()[:12],
                        "arm": row["arm"], "benchmark_id": row["benchmark_id"],
                        "fingerprint": receipt.get("fingerprint"),
                        "video_sha256": receipt.get("video_sha256"),
                        **(verdict or {"error": "all_judges_failed"})})
    write_jsonl(out / "reviews.jsonl", reviews)
    passed = sum(all(r.get(f) is True for f in FIELDS) for r in reviews)
    print(json.dumps({"judged": len(reviews), "all_checks_passed": passed}))
    return 0


def score(root, checked_path, review_path, render_path):
    checked = read_jsonl(checked_path)
    reviews = {r["key"]: r for r in read_jsonl(review_path)} if review_path else {}
    renders = read_jsonl(render_path) if render_path else []
    rendered = {f"{r['arm']}-{r['benchmark_id']}" for r in renders if r.get("success") is True}
    report = {}
    for arm in ARMS:
        rows = [r for r in checked if r["arm"] == arm]
        good = 0
        for r in rows:
            key = hashlib.sha256(f"{r['arm']}-{r['benchmark_id']}".encode()).hexdigest()[:12]
            verdict = reviews.get(key, {})
            if r["parse_status"] == "ok" and f"{r['arm']}-{r['benchmark_id']}" in rendered \
                    and all(verdict.get(f) is True for f in
                            ("correctness", "layout", "pedagogy", "narration_alignment")):
                good += 1
        report[arm] = {"n": len(rows), "parse_ok": sum(r["parse_status"] == "ok" for r in rows),
                       "rendered": sum(f"{arm}-{r['benchmark_id']}" in rendered for r in rows),
                       "primary_endpoint": good}
    print(json.dumps(report, indent=2))
    return 0


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=Path)
    parser.add_argument("--render-dir", type=Path)
    parser.add_argument("--checked", type=Path, default=Path("eval-out/checked.jsonl"))
    parser.add_argument("--reviews", type=Path)
    parser.add_argument("--renders", type=Path)
    parser.add_argument("--out", type=Path, default=Path("eval-out"))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--check-generations", action="store_true")
    mode.add_argument("--render-generations", action="store_true")
    mode.add_argument("--judge-generations", action="store_true")
    mode.add_argument("--score", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        return dry_run(root)
    if args.score:
        return score(root, args.checked, args.reviews, args.renders)
    if not args.generations:
        sys.exit("--generations is required for this mode")
    if args.check_generations:
        return check_generations(root, args.generations, args.out)
    if args.render_generations:
        return render_generations(root, args.generations, args.out / "render")
    if args.judge_generations:
        if not args.render_dir:
            sys.exit("--render-dir is required")
        return judge_generations(root, args.generations, args.render_dir, args.out / "judge")
    return 0


if __name__ == "__main__":
    sys.exit(main())
