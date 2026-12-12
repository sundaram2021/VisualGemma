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


class _NormalizeTemplate(ast.NodeTransformer):
    """Collapse a scene skeleton: constants masked, literal collections -> one datum."""

    def visit_Constant(self, node):
        node.value = "__CONST__"
        return node

    def _literal(self, node):
        return isinstance(node, (ast.Constant, ast.List, ast.Tuple, ast.Set, ast.Dict, ast.UnaryOp))

    def _collapse(self, node, kind):
        self.generic_visit(node)
        if node.elts and all(self._literal(element) for element in node.elts):
            return kind(elts=[ast.Constant(value="__DATA__")], ctx=getattr(node, "ctx", ast.Load()))
        return node

    def visit_List(self, node):
        return self._collapse(node, ast.List)

    def visit_Tuple(self, node):
        return self._collapse(node, ast.Tuple)

    def visit_Set(self, node):
        return self._collapse(node, ast.Set)


def template_hash(code):
    """Hash of the code skeleton, identical for same-template/different-data rows."""
    try:
        tree = _NormalizeTemplate().visit(ast.parse(code))
        return hashlib.sha256(ast.dump(tree).encode()).hexdigest()
    except (SyntaxError, ValueError, RecursionError):
        return None


def normalized_prompt_tokens(prompt):
    """Token multiset with data literals normalized away (for near-dup detection)."""
    text = prompt.casefold()
    text = re.sub(r"\[[^\]]*\]|\([^)]*\)", " <seq> ", text)
    text = re.sub(r"\b[+-]?[a-z]\b", " <op> ", text)
    text = re.sub(r"\d+", " <num> ", text)
    return Counter(re.findall(r"[a-z]+|<seq>|<op>|<num>", text))


def token_jaccard(first, second):
    union = sum((first | second).values())
    if not union:
        return 0.0
    return sum((first & second).values()) / union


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
    benchmark_token_sets = [normalized_prompt_tokens(row["prompt"]) for row in benchmark.values()]
    from verify_curriculum import verify_row
    from audit_labels import risks
    renders = index(read_jsonl(args.renders), "id") if args.renders else {}
    reviews = index(read_jsonl(args.reviews), "id") if args.reviews else {}
    evidence_orphans = (set(renders) | set(reviews)) - set(rows)
    if evidence_orphans:
        raise ValueError(f"evidence contains unknown IDs: {', '.join(sorted(evidence_orphans))}")

    audit, training = [], []
    seen_code = set()
    template_counts = Counter()
    max_per_template = getattr(args, "max_per_template", 4)
    for row_id, row in sorted(rows.items()):
        fingerprint = digest(row)
        status, code_hash = check_candidate(row, splits, sources)
        skeleton = template_hash(row["code"]) if isinstance(row.get("code"), str) else None
        if isinstance(row.get("code"), str) and isinstance(row.get("prompt"), str):
            deterministic, deterministic_detail = verify_row(row)
        else:
            deterministic, deterministic_detail = None, "missing_code_or_prompt"
        if status is None and row.get('source_id') == 'original-curriculum' and deterministic is None:
            status = 'missing_deterministic_recipe'
        if status is None and deterministic is False:
            # Hard gate: a VLM pass can never override a failed recomputation.
            status = "deterministic_failed"
        if status is None:
            normalized_prompt = " ".join(row["prompt"].casefold().split())
            row_tokens = normalized_prompt_tokens(row["prompt"])
            near_benchmark = any(token_jaccard(row_tokens, tokens) >= 0.85 for tokens in benchmark_token_sets)
            if normalized_prompt in benchmark_prompts or near_benchmark:
                status = "benchmark_prompt_overlap"
            else:
                status = quality_status(row, fingerprint, renders.get(row_id, {}), reviews.get(row_id, {}))
                if status == "review_failed" and deterministic is True:
                    # Deterministic trace is correct but the judge vetoed it:
                    # quarantine for denser re-judge instead of silent discard.
                    status = "judge_disagreement"
                if status == 'accepted' and reviews[row_id].get('adjudicated_by'):
                    status = 'judge_disagreement'
                if status == 'accepted' and any(risks(row)):
                    status = 'manual_review_required'
                if status == "accepted":
                    if code_hash in seen_code:
                        status = "duplicate_code"
                    elif max_per_template and skeleton is not None and \
                            template_counts[(row["family"], skeleton)] >= max_per_template:
                        status = "template_quota"
                    else:
                        seen_code.add(code_hash)
                        if skeleton is not None:
                            template_counts[(row["family"], skeleton)] += 1
        audit.append({"id": row_id, "fingerprint": fingerprint, "status": status,
                      "template_hash": skeleton, "deterministic": deterministic,
                      "deterministic_detail": deterministic_detail})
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
    parser.add_argument("--max-per-template", type=int, default=4,
                        help="max accepted rows per (family, code skeleton); 0 = unlimited")
    try:
        build(parser.parse_args())
    except (ValueError, OSError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
