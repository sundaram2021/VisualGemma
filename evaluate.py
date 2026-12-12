"""Paired held-out evaluation: base Gemma vs VisualGemma adapter.

Stages (each writes evidence; none silently upgrades a failure):
  --dry-run               print the paired manifest (12 prompts x 2 arms)
  --check-generations F   strict JSON parse + AST validity + sandbox denylist
  --render-generations    one fresh offline Docker container per scene
  --judge-generations     blind Nebius review of rendered contact sheets
                          (arm identity is never sent to the judge)
  --score                 paired per-prompt report (primary endpoint:
                          rendered within tolerance AND all four fields passed)

Generations are produced on Hugging Face Jobs by training/eval_on_hf.py;
this script never loads model weights itself.
"""
import argparse
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

from pipeline import digest, index, quality_status, read_jsonl, write_jsonl
from judge_curriculum import FIELDS, request_review
from adjudicate import ANCHORS, calibrate

ARMS = ("base", "adapter")
JUDGE = 'moonshotai/Kimi-K3.1-Pro'
JUDGES = (JUDGE, 'google/gemma-3-27b-it')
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
    if not isinstance(text, str) or "{" not in text:
        return None, "no_json_object"
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):
        return None, "json_decode_failed"
    if not isinstance(value, dict):
        return None, "json_not_object"
    for field in ("scene", "target_seconds", "narration", "code"):
        if field not in value:
            return None, "missing_" + field
    if not isinstance(value["scene"], str) or not isinstance(value["code"], str) \
            or not isinstance(value["narration"], str):
        return None, "field_type_error"
    if (not value['scene'].isidentifier() or not value['narration'].strip()
            or len(value['code']) > 30000 or type(value['target_seconds']) not in (int, float)
            or not 1 <= value['target_seconds'] <= 120):
        return None, 'invalid_fields'
    try:
        tree = ast.parse(value["code"])
        compile(tree, '<completion>', 'exec')
    except (SyntaxError, ValueError, RecursionError):
        return dict(value), "invalid_python"
    if not any(isinstance(n, ast.ClassDef) and n.name == value["scene"] for n in tree.body):
        return dict(value), "missing_scene_class"
    return dict(value), denylist_status(value["code"]) or "ok"


def decode_plan(text):
    from director import parse, compile_scene
    for repair in (False, True):
        try:
            plan = parse(text,repair)
            return dict(scene='Lesson',target_seconds=15,code=compile_scene(plan),plan=plan,
                        narration=' '.join(s[3] for s in plan['shots'])), 'ok', repair
        except (ValueError, RecursionError):
            pass
    return None,'invalid_plan',False


def load_generations(path, benchmark):
    rows = read_jsonl(path)
    by_prompt = index(benchmark, 'id')
    remaining = {(arm, key) for arm in ARMS for key in by_prompt}
    checked = []
    if len({(r.get('protocol'),r.get('prefix'),r.get('adapter_revision')) for r in rows})!=1:
        raise ValueError('mixed protocols')
    for row in rows:
        prompt_id = row.get("benchmark_id")
        if prompt_id not in by_prompt:
            raise ValueError(f"generation references unknown benchmark id: {prompt_id!r}")
        if row.get("arm") not in ARMS:
            raise ValueError(f"generation has unknown arm: {row.get('arm')!r}")
        pair = row['arm'], prompt_id
        if pair not in remaining:
            raise ValueError(f'duplicate generation: {pair}')
        remaining.remove(pair)
        repaired = False
        if row.get('protocol')=='director-v3':
            from director import INSTRUCTION
            if row.get('prefix') != INSTRUCTION:
                raise ValueError('director prompt mismatch')
            parsed,status,repaired = decode_plan(row['completion'])
        else:
            parsed, status = parse_completion(row['completion'])
        checked.append({**row, "parsed": parsed, "parse_status": status, 'repaired':repaired,
                        "prompt": by_prompt[prompt_id]["prompt"],
                        "checks": by_prompt[prompt_id]["checks"]})
    if remaining or not checked:
        raise ValueError(f'incomplete paired evaluation: {sorted(remaining)}')
    return checked


def dry_run(root):
    benchmark = read_jsonl(root / "benchmark.jsonl")
    manifest = [{"benchmark_id": row["id"], "family": row["family"], "arm": arm}
                for row in benchmark for arm in ARMS]
    print(json.dumps({"prompts": len(benchmark), "arms": list(ARMS),
                      "generations": len(manifest), "decoding": "greedy, max_new_tokens=2048",
                      "primary_endpoint": "rendered within tolerance and all four judge fields passed (first attempt)",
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


def probe(row):
    return {'id': f"{row['arm']}-{row['benchmark_id']}", 'prompt': row['prompt'],
            'checks': row['checks'], **{k: row['parsed'][k] for k in
                                      ('scene', 'code', 'target_seconds', 'narration')}}


def isolated_render(root, scene, dest):
    # The worker sees only its own scene, never benchmark checks, credentials or other receipts.
    dest.mkdir()
    user = '1000:1000' if os.name == 'nt' else f'{os.getuid()}:{os.getgid()}'
    with TemporaryDirectory() as tmp:
        for script in ('pipeline.py', 'render_pilot.py'):
            shutil.copy(root / script, tmp)
        worker = ("import json,sys,manim; from pathlib import Path; from render_pilot import render_one; "
                  "assert manim.__version__=='0.19.0'; "
                  "r=render_one(json.load(sys.stdin),Path('/out')); "
                  "Path('/out/result.json').write_text(json.dumps(r))")
        subprocess.run(['docker', 'run', '--rm', '-i', '--network=none', '--read-only',
                        '--cap-drop=ALL', '--security-opt=no-new-privileges', '--pids-limit=128',
                        '--memory=4g', '--cpus=2', '--tmpfs=/tmp:size=1g,mode=1777',
                        '--user', user, '-e', 'HOME=/tmp',
                        '-e', 'OPENBLAS_NUM_THREADS=1', '-v', f'{tmp}:/worker:ro',
                        '-v', f'{dest.resolve()}:/out', '-w', '/worker', '--entrypoint', 'python',
                        'visualgemma-render:0.19.0', '-c', worker],
                       input=json.dumps({k: scene[k] for k in ('id','scene','code','plan') if k in scene}).encode(),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=360)
    path = dest / 'result.json'
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise ValueError('invalid worker result')
    result = json.loads(path.read_bytes())
    if result.get('success') is True:
        video = dest / (scene['id'] + '.mp4')
        if video.is_symlink() or not video.is_file():
            raise ValueError('missing video')
        with video.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != result.get('video_sha256'):
                raise ValueError('video hash mismatch')
        result['sheet_sha256'] = hashlib.sha256(sheet(dest)).hexdigest()
    return {**result, 'id': scene['id'], 'fingerprint': digest(scene)}


def sheet(dest):
    path = dest / 'contact.jpg'
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 2000000:
        raise ValueError('invalid contact sheet')
    return path.read_bytes()


def render_generations(root, generations_path, out):
    benchmark = read_jsonl(root / "benchmark.jsonl")
    checked = [r for r in load_generations(generations_path, benchmark)
               if r["parse_status"] == "ok"]
    out.mkdir(parents=True, exist_ok=False)
    receipts = []
    for row in checked:
        scene = probe(row)
        if 'plan' in row['parsed']:
            scene['plan'] = row['parsed']['plan']
        receipt = isolated_render(root, scene, out / scene['id'])
        receipt['fingerprint'] = digest(probe(row))
        receipts.append({**receipt, "arm": row["arm"], "benchmark_id": row["benchmark_id"]})
    write_jsonl(out / "renders.jsonl", receipts)
    if any(r['success'] for r in receipts):
        anchors = index(read_jsonl(root / 'candidates.jsonl'), 'id')
        controls = [isolated_render(root, anchors[k], out / k) for k, _ in ANCHORS]
        write_jsonl(out / 'controls.jsonl', controls)
    print(json.dumps({"rendered": sum(r["success"] for r in receipts), "total": len(receipts)}))
    return 0


def judge_generations(root, generations_path, render_dir, out):
    key = os.environ.get("NEBIUS_API_KEY")
    if not key:
        sys.exit("NEBIUS_API_KEY is required")
    benchmark = read_jsonl(root / "benchmark.jsonl")
    checked = {f"{r['arm']}-{r['benchmark_id']}": r
               for r in load_generations(generations_path, benchmark) if r["parse_status"] == "ok"}
    renders = index(read_jsonl(render_dir / 'renders.jsonl'), 'id')
    out.mkdir(parents=True, exist_ok=False)
    reviews = []
    if any(r['success'] for r in renders.values()):
        anchors = index(read_jsonl(root / 'candidates.jsonl'), 'id')
        controls = index(read_jsonl(render_dir / 'controls.jsonl'), 'id')
        for model in JUDGES:
            if not calibrate(model, key, anchors, controls, render_dir):
                raise ValueError(f'{model} failed evaluation controls')
    for key_id, row in checked.items():
        receipt = renders.get(key_id)
        if not receipt or receipt.get("success") is not True:
            continue
        image = sheet(render_dir / key_id)
        if hashlib.sha256(image).hexdigest() != receipt['sheet_sha256'] or digest(probe(row)) != receipt['fingerprint']:
            raise ValueError('render evidence mismatch')
        votes = {m:request_review(m, key, dict(probe(row),code='') if row.get('protocol')=='director-v3' else probe(row), receipt, image) for m in JUDGES}
        verdict = consensus(votes)
        reviews.append({"id": key_id, 'votes': votes, 'sheet_sha256': receipt['sheet_sha256'],
                        "arm": row["arm"], "benchmark_id": row["benchmark_id"],
                        "fingerprint": receipt.get("fingerprint"),
                        "video_sha256": receipt.get("video_sha256"),
                        **verdict})
    write_jsonl(out / "reviews.jsonl", reviews)
    passed = sum(all(r.get(f) is True for f in FIELDS) for r in reviews)
    print(json.dumps({"judged": len(reviews), "all_checks_passed": passed}))
    return 0


def consensus(votes):
    if set(votes) != set(JUDGES) or any(type(v.get(f)) is not bool for v in votes.values() for f in FIELDS):
        raise ValueError('missing or invalid blind vote')
    return {f:all(v[f] for v in votes.values()) for f in FIELDS}


def score(root, checked_path, review_path, render_path):
    if not render_path or not review_path:
        raise ValueError('both render and review files required')
    benchmark = read_jsonl(root / 'benchmark.jsonl')
    checked = load_generations(checked_path, benchmark)
    reviews = index(read_jsonl(review_path), 'id')
    renders = index(read_jsonl(render_path), 'id')
    expected = {probe(r)['id'] for r in checked if r['parse_status'] == 'ok'}
    if set(renders) != expected or set(reviews) != {k for k, v in renders.items() if v['success'] is True}:
        raise ValueError('incomplete or unexpected evidence')
    report = {arm: dict(n=len(benchmark), parse_ok=0, rendered=0, primary_endpoint=0) for arm in ARMS}
    for arm in ARMS:
        rows = [r for r in checked if r['arm']==arm]
        report[arm]['field_passes'] = dict.fromkeys(FIELDS,0)
        report[arm]['after_repair'] = dict(parse_ok=0,rendered=0,passed=0)
        if all('seconds' in r for r in rows):
            report[arm]['mean_generation_seconds'] = round(sum(r['seconds'] for r in rows)/len(rows),2)
    pairs = {b['id']: {} for b in benchmark}
    for row in checked:
        counts = report[row['arm']]
        status = row['parse_status']
        if status == 'ok':
            counts['parse_ok'] += int(not row['repaired'])
            counts['after_repair']['parse_ok'] += 1
            scene = probe(row)
            receipt = renders[scene['id']]
            fingerprint = digest(scene)
            if receipt.get('fingerprint') != fingerprint or type(receipt['success']) is not bool:
                raise ValueError('invalid render receipt')
            status = 'render_failed'
            if receipt['success']:
                counts['rendered'] += int(not row['repaired'])
                counts['after_repair']['rendered'] += 1
                verdict = reviews[scene['id']]
                aggregate = consensus(verdict['votes'])
                if (any(verdict.get(f) != aggregate[f] for f in FIELDS) or verdict.get('sheet_sha256') != receipt['sheet_sha256']
                        or verdict.get('fingerprint') != fingerprint or verdict.get('video_sha256') != receipt['video_sha256']
                        or any(type(verdict.get(f)) is not bool for f in FIELDS)):
                    raise ValueError('invalid review evidence')
                for f in FIELDS:
                    counts['field_passes'][f] += int(aggregate[f] and not row['repaired'])
                status = quality_status(scene, fingerprint, receipt, verdict)
                if row.get('protocol') == 'explicit-json-v1' and scene['target_seconds'] != 15:
                    status = 'wrong_target_duration'
                if status.endswith('_pending'):
                    raise ValueError('unverified evidence')
                counts['primary_endpoint'] += int(status == 'accepted' and not row['repaired'])
                counts['after_repair']['passed'] += int(status=='accepted')
        pairs[row['benchmark_id']][row['arm']] = ('repaired_' if row['repaired'] else '')+status
    report['pairs'] = pairs
    report['revision_model'] = checked[0].get('revision_model')
    report['judges'] = JUDGES if reviews else []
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
