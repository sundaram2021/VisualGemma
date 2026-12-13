# V8 experiment
"""V8: keep V7 train/validation rows (already PREFIX7), mine V7-adapter drafts
on fresh non-benchmark problems, add capped natural repair/preference rows,
train and compare against V7.

Patterns reused: train_v7 (PREFIX7, bench-inclusive solve/score, publish
config, train() monkeypatch of train_v5, evaluate() copy-adapt),
train_v5 (DEST/ADAPTER monkeypatch target, paired evaluation worker), and
mining_v5 (embedded training/v5_*_drafts.py-style HF mining job with a
base64 DRAFT_PAYLOAD, classify() categories, repair/preference shape).

Shared-file note: training/train_visualgemma.py (and
training/launch_hf_job.py check_training_data) only allow-list grounded
versions up to v7-grounded in this worktree. prepare() prints
V8_SHARED_PATCH_NEEDED when 'v8-grounded' is missing instead of editing
those shared files here; the main agent patches them after merge.
"""
import base64
from collections import Counter
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import sys

from director_data import record
from pipeline import digest, read_jsonl, write_jsonl, index
from prepare_v2 import sha
import bench_ops
import grounded
import trace_ops
import train_v5
import train_v7
import transfer_data
import v5_protocol
import v5_skills
import visual_ops

# No V7 dataset revision was found in repo files/logs (no
# PRIVATE_DATASET_VERIFIED line for visualgemma-grounded-v7), so V7DATA_REV
# stays None and prepare() resolves/pins the repo HEAD via
# api.dataset_info(V7DATA) at runtime (fail if missing). A future operator
# may pin by setting V7DATA_REV (or env VG_V7DATA_REV) to a 40-hex sha.
V7DATA = 'sundaram2021/visualgemma-grounded-v7'
V7DATA_REV = None
V7ADAPTER = 'sundaram2021/visualgemma-gemma4-e4b-v7-sft'
V7ADAPTER_REV = '759f4edee4cb106bd5161a8a72a0098fbd5dacac'
DEST8 = 'sundaram2021/visualgemma-grounded-v8'
ADAPTER8 = 'sundaram2021/visualgemma-gemma4-e4b-v8-sft'
RESULTS8 = 'sundaram2021/visualgemma-v8-results'
MINING = 'sundaram2021/visualgemma-v8-mining'
MINING_REPO = MINING

PREFIX7 = train_v7.PREFIX7
DEMO7 = train_v7.DEMO7


def solve(op, args):
    """Bench-inclusive dispatch, delegated to train_v7.solve."""
    return train_v7.solve(op, args)


def score(raw, case):
    """Bench-inclusive scoring, delegated to train_v7.score."""
    return train_v7.score(raw, case)


def questions():
    """72 evaluation inputs: v5_protocol.cases() (32) + v7 bench (40).

    train_v7 has no questions() helper in this worktree; its evaluate()
    default is exactly cases()+bench, so fall back to that when absent.
    """
    fn = getattr(train_v7, 'questions', None)
    if callable(fn):
        return list(fn())
    return v5_protocol.cases() + train_v7.bench_rows_load()


def _gold(row):
    return json.loads(row['messages'][1]['content'])


def _sig(op, args):
    return digest([op, args])


def _sig_of_gold(gold):
    return digest([gold['op'], gold['args']])


def _all_benchmark_sigs():
    """Signatures in ALL benchmarks: fresh.jsonl (via grounded.fresh()),
    v5_holdout.jsonl, v6_holdout.jsonl, v7_bench.jsonl."""
    sigs = {_sig(r['op'], r['args']) for r in grounded.fresh()}
    for name in ('v5_holdout.jsonl', 'v6_holdout.jsonl', 'v7_bench.jsonl'):
        for r in read_jsonl(Path(name)):
            sigs.add(_sig(r['op'], r['args']))
    return sigs


def problems(excluded_sigs=None):
    """Fresh mining pool, deterministic order, stratified cap 7 per op.

    Pool: trace_ops.examples() + v5_skills.examples() +
    transfer_data.examples(), in that order. Deduped by
    digest([op, args]); signatures in any benchmark (see
    _all_benchmark_sigs) or in excluded_sigs (V7 train/validation, loaded
    in prepare) are dropped. At most 7 kept per op (~120 max over 18 ops).
    """
    excluded = _all_benchmark_sigs() | set(excluded_sigs or ())
    seen = set()
    counts = Counter()
    out = []
    for source in (trace_ops.examples, v5_skills.examples, transfer_data.examples):
        for op, args, prompt in source():
            sig = _sig(op, args)
            if sig in seen or sig in excluded:
                continue
            seen.add(sig)
            if counts[op] >= 7:
                continue
            try:
                gold, _plan = solve(op, args)
            except Exception:
                continue
            if gold.get('op') != op or digest(gold.get('args')) != digest(args):
                continue
            counts[op] += 1
            out.append(dict(id=f'{op}-{counts[op]:02d}', op=op, args=args,
                            prompt=prompt, gold=gold))
    return out


def classify(raw, gold):
    """mining_v5.classify extended to all ops via train_v7.solve dispatch.

    Returns one of: invalid / operands / numeric_error / correct /
    ambiguous. The expected program is recomputed via solve() when
    possible; `gold` is the fallback.
    """
    if not isinstance(gold, dict) or 'op' not in gold or 'args' not in gold:
        return 'invalid'
    try:
        expected, _plan = solve(gold['op'], gold['args'])
    except Exception:
        expected = gold
    try:
        obj = json.loads(raw)
    except (ValueError, TypeError):
        return 'invalid'
    if (not isinstance(obj, dict) or set(obj) != {'op', 'args', 'trace'}
            or type(obj['trace']) is not list or not obj['trace']
            or not all(type(x) is str for x in obj['trace'])):
        return 'invalid'
    if obj['op'] != expected['op'] or digest(obj['args']) != digest(expected['args']):
        return 'operands'
    if obj['trace'] == expected['trace']:
        return 'correct'
    # Equivalent number representations or a different breakdown are not negatives.
    from fractions import Fraction
    if len(obj['trace']) != len(expected['trace']):
        return 'ambiguous'
    try:
        if any(Fraction(x) != Fraction(y) for x, y in zip(obj['trace'], expected['trace'])):
            return 'numeric_error'
    except (ValueError, ZeroDivisionError):
        pass
    return 'ambiguous'


def mine(api, cases=None):
    """Mine V7-adapter drafts on `cases` (default: problems()).

    If MINING already exists, reuse its sha. Otherwise launch an HF H200
    job mirroring mining_v5.mine: bootstrap_halo.sh prefix + embedded
    training/v8_drafts.py heredoc with the base64 DRAFT_PAYLOAD replaced
    (worker merges V7ADAPTER on Gemma bf16/eager, greedy raw generation
    only, max_new_tokens=192, uploads drafts.jsonl {id,raw,...}).
    Only PREFIX7+prompt questions are sent, never gold traces.
    Returns the mining repo sha.
    """
    from training.launch_hf_job import follow
    if api.repo_exists(MINING, repo_type='dataset'):
        info = api.dataset_info(MINING)
        if not getattr(info, 'private', True):
            raise ValueError('expected private mining repo')
        print('V8_MINING_REUSED', MINING, info.sha, flush=True)
        return info.sha
    if cases is None:
        cases = problems()
    requests = [(c['id'], PREFIX7 + c['prompt']) for c in cases]
    # Stage inputs as files (the jobs API rejects oversized inline commands).
    api.create_repo(MINING, repo_type='dataset', private=True, exist_ok=False)
    api.upload_file(repo_id=MINING, repo_type='dataset', path_in_repo='prompts.json',
                    path_or_fileobj=json.dumps(requests).encode(),
                    commit_message='V8 mining prompts (no gold traces)')
    api.upload_file(repo_id=MINING, repo_type='dataset', path_in_repo='worker.py',
                    path_or_fileobj=Path('training/v8_drafts.py').read_bytes(),
                    commit_message='V8 mining worker')
    stage_rev = api.dataset_info(MINING).sha
    bootstrap = Path('training/bootstrap_halo.sh').read_text().split('python -c "import os,runpy;')[0]
    bootstrap += ("python - <<'PY'\nfrom huggingface_hub import hf_hub_download\nimport os, shutil\n"
                  "for name in ('prompts.json', 'worker.py'):\n"
                  "    p = hf_hub_download(os.environ['VG_OUTPUT'], name, repo_type='dataset',\n"
                  "                        revision=os.environ['VG_STAGE_REV'], token=os.environ['HF_TOKEN'])\n"
                  "    shutil.copy(p, name)\nPY\npython worker.py\n")
    job = api.run_job(image='nvcr.io/nvidia/pytorch:26.03-py3', flavor='h200', timeout=1200,
        env=dict(VG_MODEL='google/gemma-4-E4B-it',
                 VG_BASE='4ecc2ba63bcac23ba4a767fc87025b1450f84c9c',
                 VG_SFT=V7ADAPTER, VG_REV=V7ADAPTER_REV, VG_OUTPUT=MINING, VG_STAGE_REV=stage_rev,
                 VG_PROMPTS='prompts.json'),
        secrets={'HF_TOKEN': os.environ['HF_TOKEN']},
        command=['bash', '-c', bootstrap])
    print('V8_MINING_JOB', job.id, flush=True)
    follow(api, job.id, 65, 20)
    info = api.dataset_info(MINING)
    if not getattr(info, 'private', True):
        raise ValueError('expected private mining repo')
    files = {x.rfilename for x in (info.siblings or [])}
    if 'drafts.jsonl' not in files:
        raise ValueError('mining job did not upload drafts.jsonl')
    print('V8_MINING_PINNED', MINING, info.sha, flush=True)
    return info.sha


def _resolve_v7_rev(api):
    """Pin V7DATA: pinned constant/env if set, else repo HEAD. Fail if missing."""
    rev = V7DATA_REV or (os.environ.get('VG_V7DATA_REV') or '').strip() or None
    try:
        info = api.dataset_info(V7DATA, revision=rev) if rev else api.dataset_info(V7DATA)
    except Exception as error:
        raise ValueError(f'V7 dataset missing or unresolvable: {V7DATA}') from error
    pinned = info.sha
    if not re.fullmatch(r'[0-9a-f]{40}', pinned or ''):
        raise ValueError(f'V7 dataset HEAD is not a full sha: {pinned!r}')
    if rev and pinned != rev:
        raise ValueError('V7 dataset revision did not resolve to the pinned sha')
    if not getattr(info, 'private', True):
        raise ValueError('expected private V7 dataset')
    print('V7DATA_PINNED', V7DATA, pinned, 'source=' + ('pinned' if rev else 'HEAD'), flush=True)
    return pinned


def _load(api, repo, filename, revision):
    return read_jsonl(Path(api.hf_hub_download(repo, filename, repo_type='dataset', revision=revision)))


def _note_shared_v8_patch():
    for shared in ('training/train_visualgemma.py', 'training/launch_hf_job.py'):
        if Path(shared).exists() and 'v8-grounded' not in Path(shared).read_text():
            print('V8_SHARED_PATCH_NEEDED', shared, 'version list lacks v8-grounded', flush=True)


def _publish_v8(splits, bench, sources, repair_count, preference_rows,
                mining_sha, class_counts, mining_count):
    # Copy-adapt of train_v7._publish_v7: same training config
    # (max_length 1536, lr 5e-5, eval at half of max_steps via
    # steps=ceil(len(train)/4), max_steps=2*steps, load_best), but
    # manifest/files for v8 plus preference.jsonl when present.
    from publish_v2 import publish, profile, AutoTokenizer, MODEL, MODEL_REVISION
    import yaml
    train, val = splits['train'], splits['validation']
    random.Random(42).shuffle(train)
    folder = Path('build/combined-v8')
    (folder / 'training').mkdir(parents=True, exist_ok=True)
    for split, rows in splits.items():
        write_jsonl(folder / (split + '.jsonl'), rows)
    if preference_rows:
        write_jsonl(folder / 'preference.jsonl', preference_rows)
    elif (folder / 'preference.jsonl').exists():
        (folder / 'preference.jsonl').unlink()
    for file in ('benchmark.jsonl', 'fresh.jsonl', 'v5_holdout.jsonl', 'v6_holdout.jsonl',
                 'v7_bench.jsonl', 'bench_ops.py',
                 'training/train_visualgemma.py', 'training/bootstrap_halo.sh'):
        if Path(file).exists():
            shutil.copyfile(file, folder / file)
    benchmark_rows = len(read_jsonl(Path('benchmark.jsonl')))
    config = yaml.safe_load(Path('training/sft.yaml').read_bytes())
    steps = math.ceil(len(train) / 4)
    config.update(max_steps=steps * 2, max_length=1536, warmup_steps=6, learning_rate=5e-5,
                  save_steps=steps, eval_steps=steps, save_total_limit=2, eval_strategy='steps',
                  prediction_loss_only=True, per_device_eval_batch_size=1, load_best_model_at_end=True,
                  metric_for_best_model='eval_loss', greater_is_better=False)
    (folder / 'training/sft.yaml').write_text(yaml.safe_dump(config))
    tok = AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REVISION, token=False)
    manifest = dict(version='v8-grounded', sources=sources,
                    training_families=sorted({x['family'] for x in train}),
                    train_sha256=sha(folder / 'train.jsonl'), validation_sha256=sha(folder / 'validation.jsonl'),
                    accepted_rows=len(train), validation_rows=len(val), benchmark_rows=benchmark_rows,
                    bench_rows=len(bench), repair_rows=repair_count,
                    preference_rows=len(preference_rows), mining_rows=mining_count,
                    mining_revision=mining_sha, class_counts=class_counts,
                    holdout=digest(bench),
                    train=profile(tok, train, config), validation=profile(tok, val, config))
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    (folder / 'README.md').write_text('''---
configs:
- config_name: default
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: validation.jsonl
---
# VisualGemma V8 grounded
V7 train/validation rows kept unchanged (already PREFIX7), plus natural
draft-repair rows (and preference.jsonl pairs) mined from V7-adapter drafts
on fresh problems disjoint from all benchmarks and from V7 train/validation
signatures, capped per op. Validation signatures are disjoint from bench
and train signatures. Only train.jsonl is for optimization.
''')
    print('PROFILE', json.dumps(manifest), flush=True)
    publish(folder, DEST8)


def prepare(api):
    _note_shared_v8_patch()
    bench = train_v7.bench_rows_load()
    bench_sigs = _all_benchmark_sigs()
    v7_rev = _resolve_v7_rev(api)

    def load(filename, revision):
        return _load(api, V7DATA, filename, revision)

    splits = {'train': [], 'validation': []}
    for split in splits:
        for row in load(split + '.jsonl', v7_rev):
            row = copy.deepcopy(row)
            messages = row['messages']
            if not messages[0]['content'].startswith(PREFIX7):
                raise ValueError('V7 row not in PREFIX7 format: ' + str(row.get('lesson_id')))
            gold = _gold(row)
            row['family'] = row.get('family') or gold['op']
            row.setdefault('task', 'correct' if 'correct this draft' in messages[0]['content'] else 'solve')
            splits[split].append(row)

    v7_sigs = {_sig_of_gold(_gold(r)) for rows in splits.values() for r in rows}
    cases = problems(v7_sigs)
    if not cases:
        raise ValueError('no mining problems left after exclusions')
    mining_sha = mine(api, cases)
    drafts = index(_load(api, MINING, 'drafts.jsonl', mining_sha), 'id')
    if set(drafts) != {c['id'] for c in cases}:
        raise ValueError('mining drafts do not match problems (stale mining repo?)')

    base_lesson_ids = {r.get('lesson_id') for rows in splits.values() for r in rows}
    repairs, preferences = [], []
    class_counts = Counter()
    skipped = Counter()
    repair_per_op = Counter()
    for case in cases:
        draft = drafts[case['id']]
        question = PREFIX7 + case['prompt']
        if 'sft' in draft and draft['sft'] != V7ADAPTER_REV:
            raise ValueError('stale mining draft adapter revision: ' + case['id'])
        if 'prompt_sha256' in draft and draft['prompt_sha256'] != hashlib.sha256(question.encode()).hexdigest():
            raise ValueError('stale mining draft prompt: ' + case['id'])
        raw = draft.get('raw') if isinstance(draft.get('raw'), str) else ''
        reason = classify(raw, case['gold'])
        class_counts[reason] += 1
        if reason not in ('numeric_error', 'invalid'):
            continue
        if not raw.strip() or '<|' in raw or '|>' in raw:
            skipped['special_or_empty'] += 1
            continue
        if repair_per_op[case['op']] >= 8:
            skipped['per_op_cap'] += 1
            continue
        repair_per_op[case['op']] += 1
        clean = raw.strip()
        lesson_id = f"{case['id']}-v8repair"
        while lesson_id in base_lesson_ids or any(r['lesson_id'] == lesson_id for r in repairs):
            lesson_id += 'x'
        sample = dict(record(question + '\nCheck and correct this draft: ' + clean, case['gold']),
                      lesson_id=lesson_id, family=case['op'], task='correct')
        repairs.append(sample)
        if reason == 'numeric_error':
            preferences.append(dict(prompt=sample['messages'][:1], chosen=sample['messages'][1:],
                                    rejected=[dict(role='assistant', content=clean)]))
    splits['train'].extend(repairs)
    print('V8_CLASS_COUNTS', json.dumps(dict(class_counts)), flush=True)
    print('V8_REPAIRS', len(repairs), Counter(r['family'] for r in repairs),
          'preferences', len(preferences), 'skipped', dict(skipped),
          'problems', len(cases), 'mining', mining_sha, flush=True)

    val_sigs = {_sig_of_gold(_gold(r)) for r in splits['validation']}
    train_ids = {r.get('lesson_id') for r in splits['train']}
    val_ids = {r.get('lesson_id') for r in splits['validation']}
    if train_ids & val_ids:
        raise ValueError('train/validation lesson_id overlap')
    used = {}
    for name in ('train', 'validation'):
        kept = []
        for row in splits[name]:
            gold = _gold(row)
            sig = _sig_of_gold(gold)
            if sig in bench_sigs:
                if name == 'validation':
                    raise ValueError('benchmark signature overlap in validation: ' + str(row.get('lesson_id')))
                print('V8_DROPPED_BENCH_OVERLAP', row.get('lesson_id'), flush=True)
                continue
            if used.setdefault(sig, name) != name:
                raise ValueError('validation signature overlap with train')
            computed, _plan = solve(gold['op'], gold['args'])
            if computed != gold:
                raise ValueError('trace does not reproduce via solve: ' + str(row.get('lesson_id')))
            kept.append(row)
        splits[name] = kept
    _publish_v8(splits, bench, [v7_rev, mining_sha], len(repairs), preferences,
                mining_sha, dict(class_counts), len(cases))


def train(api, revision):
    # Copy-adapt of train_v7.train: train_v5.train reads the revision from
    # sys.argv[2], so stage it there and restore argv afterwards.
    if not re.fullmatch(r'[0-9a-f]{40}', revision or ''):
        raise ValueError('train() needs a full 40-hex dataset revision')
    train_v5.DEST = DEST8
    train_v5.ADAPTER = ADAPTER8
    argv = list(sys.argv)
    if len(argv) < 3 or argv[2] != revision:
        sys.argv = [argv[0] if argv else 'train_v8.py', 'train', revision]
    try:
        return train_v5.train(api, DEST8, ADAPTER8)
    finally:
        sys.argv = argv


def evaluate(api, inputs=None, baseline=(V7ADAPTER, V7ADAPTER_REV), adapter=ADAPTER8,
             results=RESULTS8, demo=DEMO7, arms=('v7', 'v8')):
    # Copy-adapt of train_v7.evaluate: baseline V7 vs ADAPTER8, PREFIX7
    # worker prefix, bench ops in the worker grammar, local
    # bench-inclusive scoring/section logic.
    from training.launch_hf_job import follow
    train_v5.PREFIX = PREFIX7
    bench = train_v7.bench_rows_load()
    bench_ids = {r['id'] for r in bench}
    if inputs is None:
        inputs = questions()
    index(inputs, 'id')
    examples = []
    bench_examples = getattr(bench_ops, 'examples', None)
    if callable(bench_examples):
        try:
            examples = [(i[0], i[1], i[2]) for i in bench_examples()
                        if isinstance(i[0], str) and isinstance(i[1], list) and isinstance(i[2], str)]
        except Exception:
            examples = []
    ops_eff = train_v7.BENCH_OPS | {r['op'] for r in bench} | {op for op, _a, _p in examples}
    prompts = [(r['id'], r['prompt']) for r in inputs] + [('demo', demo)]
    prompt_by_id = dict(prompts)
    config = dict(prompts=prompts, prefix=PREFIX7,
                  ops=sorted(trace_ops.OPS | visual_ops.OPS | v5_skills.OPS | ops_eff),
                  arms={arms[0]: list(baseline), arms[1]: [adapter, api.model_info(adapter).sha]})
    code = Path('training/bootstrap_halo.sh').read_text().split('python -c "import os,runpy;')[0]
    code += '\ncd /tmp\n'
    for name, data in [('constrained.py', Path('constrained.py').read_bytes()),
                       ('inputs.json', json.dumps(config).encode())]:
        code += f'echo {base64.b64encode(data).decode()} | base64 -d > {name}\n'
    code += "python - <<'PY'\n" + Path('training/v5_eval.py').read_text() + "\nPY\n"
    if not api.repo_exists(results, repo_type='dataset'):
        job = api.run_job(image='nvcr.io/nvidia/pytorch:26.03-py3', flavor='h200', timeout=1800,
                          command=['bash', '-c', code], secrets={'HF_TOKEN': os.environ['HF_TOKEN']},
                          env={'VG_OUTPUT': results})
        print('EVAL_JOB', job.id, flush=True)
        follow(api, job.id, 95, 20)
    info = api.dataset_info(results)
    rows = read_jsonl(Path(api.hf_hub_download(results, 'attempts.jsonl', repo_type='dataset',
                                               revision=info.sha)))
    refs = index(inputs, 'id')
    remaining = {(arm, key) for arm in config['arms'] for key, _ in prompts}
    summary = {}
    out = Path('build/measure')
    out.mkdir(parents=True, exist_ok=True)
    for r in rows:
        key, arm = r['id'], r['arm']
        remaining.remove((arm, key))
        if r['revision'] != config['arms'][arm][1] or r['prompt'] != prompt_by_id[key]:
            raise ValueError('stale evidence')
        if key == 'demo':
            if arm == arms[1]:
                (out / 'demo.json').write_text(json.dumps(r, indent=2))
            continue
        section = train_v7._section(key, bench_ids)
        for mode in ('raw', 'final'):
            status = score(r[mode], refs[key])
            summary.setdefault(f'{arm}_{section}_{mode}', Counter())[status] += 1
    if remaining:
        raise ValueError('missing generations')
    report = dict(revision=info.sha, arms=config['arms'], summary=summary)
    print('V8_REPORT', json.dumps(report))
    (out / 'scores.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    from huggingface_hub import HfApi
    api = HfApi(token=os.environ['HF_TOKEN'])
    stage = sys.argv[1]
    if stage == 'prepare':
        prepare(api)
    elif stage == 'train':
        train(api, sys.argv[2])
    elif stage in ('eval', 'evaluate'):
        evaluate(api)
    else:
        raise SystemExit('unknown stage')
