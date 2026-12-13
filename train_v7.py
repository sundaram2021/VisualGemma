# V7 experiment
"""V7: re-prefix V6 data with the bench spec, add bench-only natural repairs, train and compare against V6.

Reuses train_v5.train by import (monkeypatching train_v5.DEST/ADAPTER/PREFIX) and
publish_v2.publish/profile. bench_ops is imported from the repo root; its solve
dispatch is wrapped locally in solve() here without editing v5_protocol.py.
evaluate() is a copy-adapt of train_v5.evaluate because the original cannot score
bench ops (v5_protocol.score/solve have no bench dispatch, its ops list omits
bench ops, and its section logic assumes numeric-suffixed fresh/v5 ids).
"""
import base64
from collections import Counter
import copy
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
import trace_ops
import train_v5
import v5_protocol
import v5_skills
import visual_ops

import bench_ops

V6_DATA = 'sundaram2021/visualgemma-grounded-v6'
V6_DATA_REV = '2a82518d6b8bbdea9f93e55cad971e8e90cb4bfc'
V6_ATTEMPTS = 'sundaram2021/visualgemma-v6-results'
V6_ATTEMPTS_REV = 'bcb7922824ae1df499882e2d049193881e70369b'
EXPANSION = 'sundaram2021/visualgemma-v7-expansion'
DEST7 = 'sundaram2021/visualgemma-grounded-v7'
ADAPTER7 = 'sundaram2021/visualgemma-gemma4-e4b-v7-sft'
RESULTS7 = 'sundaram2021/visualgemma-v7-results'
V6_MODEL = 'sundaram2021/visualgemma-gemma4-e4b-v6-sft'
V6_MODEL_REV = 'f78d585a694c6da8af544648f67971b0a53db14c'
DEMO7 = ('Explain why the probability of blue changes when drawing without replacement. '
         'A bag has 4 red and 4 blue counters. The first draw was red. '
         'What is the chance of blue on the second draw?')

PREFIX5 = v5_protocol.PREFIX
_v5_solve = v5_protocol.solve


def _spec_text():
    spec = getattr(bench_ops, 'SPEC', None)
    if callable(spec):
        spec = spec()
    if not isinstance(spec, str):
        raise ValueError('bench_ops.SPEC must be exposed as a string')
    return spec


SPEC7 = _spec_text()
PREFIX7 = PREFIX5 + SPEC7


def _bench_ops():
    ops = getattr(bench_ops, 'OPS', None)
    if isinstance(ops, dict):
        return set(ops)
    if ops:
        return set(ops)
    for name in ('SOLVERS', '_SOLVERS'):
        table = getattr(bench_ops, name, None)
        if isinstance(table, dict):
            return set(table)
    return set()


BENCH_OPS = _bench_ops()


def _bench_solve(op, args):
    fn = getattr(bench_ops, 'solve', None)
    if not callable(fn):
        raise ValueError('bench_ops.solve(op,args) is required')
    result = fn(op, args)
    if isinstance(result, tuple) and len(result) == 2:
        first, plan = result
        if isinstance(first, dict) and 'trace' in first:
            gold = dict(first)
        elif isinstance(first, (list, tuple)):
            gold = dict(op=op, args=args, trace=[str(x) for x in first])
        else:
            raise ValueError('unrecognised bench_ops.solve result')
        gold.setdefault('op', op)
        gold.setdefault('args', args)
        return gold, plan
    if isinstance(result, dict) and 'trace' in result:
        gold = dict(result)
        gold.setdefault('op', op)
        gold.setdefault('args', args)
        return gold, None
    if isinstance(result, (list, tuple)):
        return dict(op=op, args=args, trace=[str(x) for x in result]), None
    raise ValueError('unrecognised bench_ops.solve result')


def solve(op, args):
    """Local dispatch: bench ops first, then the original v5_protocol dispatch."""
    if op in BENCH_OPS:
        return _bench_solve(op, args)
    try:
        return _v5_solve(op, args)
    except Exception:
        if callable(getattr(bench_ops, 'solve', None)):
            return _bench_solve(op, args)
        raise


def score(raw, case):
    """Copy of v5_protocol.score adapted to the bench-inclusive local solve()."""
    try:
        obj = json.loads(raw)
        if (not isinstance(obj, dict) or set(obj) != {'op', 'args', 'trace'} or not isinstance(obj['op'], str)
                or not isinstance(obj['trace'], list) or not all(type(v) is str for v in obj['trace'])):
            return 'invalid'
        correct, _ = solve(obj['op'], obj['args'])
    except (ValueError, TypeError, KeyError, ArithmeticError, RecursionError, IndexError):
        return 'invalid'
    if obj['op'] != case['op'] or digest(obj['args']) != digest(case['args']):
        return 'wrong_operands'
    return 'exact' if correct['trace'] == obj['trace'] else 'wrong_trace'


def bench_rows_load():
    rows = read_jsonl(Path('v7_bench.jsonl'))
    if not rows:
        raise ValueError('empty v7_bench.jsonl')
    index(rows, 'id')
    for row in rows:
        if not isinstance(row.get('prompt'), str) or not isinstance(row.get('op'), str) or 'args' not in row:
            raise ValueError('bench row needs id/prompt/op/args: %r' % (row.get('id'),))
        gold, _ = solve(row['op'], row['args'])
        if 'answer' in row and gold['trace'] != [str(x) for x in row['answer']]:
            raise ValueError('bench answer mismatch: ' + row['id'])
    return rows


def _gold(row):
    return json.loads(row['messages'][1]['content'])


def _sig_of_gold(gold):
    return digest([gold['op'], gold['args']])


def _bench_examples():
    fn = getattr(bench_ops, 'examples', None)
    if not callable(fn):
        return []
    try:
        items = list(fn())
    except Exception:
        return []
    out = []
    for item in items:
        try:
            op, args, prompt = item[0], item[1], item[2]
        except Exception:
            continue
        if isinstance(op, str) and isinstance(args, list) and isinstance(prompt, str):
            out.append((op, args, prompt))
    return out


def _repair_rows(attempts, bench_sigs, val_sigs, by_id, by_prompt, bench_ops_eff):
    """Natural repairs (mining_v5 pattern) from V6 attempts.

    Only new bench-op signatures outside v7_bench.jsonl whose gold is computable
    via the local bench-inclusive solve(), with a non-empty, non-leaking draft
    that is not already exactly gold. Prefers the v6 arm when present.
    """
    pool = [r for r in attempts if r.get('arm') == 'v6'] or list(attempts)
    seen = set()
    repairs = []
    for attempt in pool:
        aid = attempt.get('id') or ''
        if aid == 'demo':
            continue
        draft = (attempt.get('raw') or attempt.get('final') or '').strip()
        if not draft or '<|' in draft or '|>' in draft:
            continue
        prompt = attempt.get('prompt') or ''
        target = None
        case = by_id.get(aid)
        if case and 'op' in case and 'args' in case:
            target = (case['op'], case['args'])
        elif prompt in by_prompt:
            target = by_prompt[prompt]
        else:
            try:
                obj = json.loads(draft)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict) and isinstance(obj.get('op'), str) and isinstance(obj.get('args'), list):
                target = (obj['op'], obj['args'])
            else:
                continue
        op, args = target
        if op not in bench_ops_eff:
            continue
        sig = digest([op, args])
        if sig in bench_sigs or sig in val_sigs:
            continue
        try:
            gold, _plan = solve(op, args)
        except Exception:
            continue
        if gold.get('op') != op or digest(gold.get('args')) != digest(args):
            continue
        try:
            if json.loads(draft) == gold:
                continue
        except (ValueError, TypeError):
            pass
        key = (sig, draft, prompt)
        if key in seen:
            continue
        seen.add(key)
        user = PREFIX7 + prompt + '\nCheck and correct this draft: ' + draft
        repairs.append(dict(record(user, gold),
                            lesson_id='%s-repair-%02d' % (aid or 'v7-repair', len(repairs) + 1),
                            family=op, task='correct'))
    return repairs


def _publish_v7(splits, bench, sources, repair_count, expansion_count):
    # Copy-adapt of train_v5.release: same training config, but manifest/files
    # for v7 (v7_bench.jsonl, bench_ops.py) instead of the hardcoded v5/v6 set.
    from publish_v2 import publish, profile, AutoTokenizer, MODEL, MODEL_REVISION
    import yaml
    train, val = splits['train'], splits['validation']
    random.Random(42).shuffle(train)
    folder = Path('build/combined-v7')
    (folder / 'training').mkdir(parents=True)
    for split, rows in splits.items():
        write_jsonl(folder / (split + '.jsonl'), rows)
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
    manifest = dict(version='v7-grounded', sources=sources,
                    training_families=sorted({x['family'] for x in train}),
                    train_sha256=sha(folder / 'train.jsonl'), validation_sha256=sha(folder / 'validation.jsonl'),
                    accepted_rows=len(train), validation_rows=len(val), benchmark_rows=benchmark_rows,
                    bench_rows=len(bench), repair_rows=repair_count, expansion_rows=expansion_count,
                    holdout=digest(bench),
                    train=profile(tok, train, config), validation=profile(tok, val, config))
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    (folder / 'README.md').write_text(f'''---
configs:
- config_name: default
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: validation.jsonl
---
# VisualGemma V7 grounded
V6 grounded splits re-prefixed with the bench operator specification, plus
natural draft-repair rows mined only from non-benchmark bench signatures,
plus the optional screened expansion when pinned.
Validation signatures are disjoint from bench and train signatures.
Only train.jsonl is for optimization.
''')
    print('PROFILE', json.dumps(manifest), flush=True)
    publish(folder, DEST7)


def prepare(api):
    bench = bench_rows_load()
    bench_sigs = {digest([r['op'], r['args']]) for r in bench}
    if len(bench_sigs) != len(bench):
        raise ValueError('duplicate bench signatures')

    def load(repo, filename, revision):
        return read_jsonl(Path(api.hf_hub_download(repo, filename, repo_type='dataset', revision=revision)))

    splits = {'train': [], 'validation': []}
    stripped_prompts = {}
    for split in splits:
        for row in load(V6_DATA, split + '.jsonl', V6_DATA_REV):
            row = copy.deepcopy(row)
            messages = row['messages']
            if not messages[0]['content'].startswith(PREFIX5):
                raise ValueError('unexpected prompt prefix in V6 row: ' + str(row.get('lesson_id')))
            bare = messages[0]['content'][len(PREFIX5):]
            gold = _gold(row)
            stripped_prompts[bare] = (gold['op'], gold['args'])
            messages[0]['content'] = PREFIX7 + bare
            row['family'] = row.get('family') or gold['op']
            row.setdefault('task', 'correct' if 'correct this draft' in messages[0]['content'] else 'solve')
            splits[split].append(row)

    sources = [V6_DATA_REV, V6_ATTEMPTS_REV]
    expansion_rows = 0
    expansion_rev = (os.environ.get('VG_EXPANSION_REV') or '').strip() or None
    if expansion_rev is None and api.repo_exists(EXPANSION, repo_type='dataset'):
        expansion_rev = api.dataset_info(EXPANSION).sha
        print('V7_EXPANSION_UNPINNED', EXPANSION, expansion_rev, flush=True)
    if expansion_rev:
        sources.append(expansion_rev)
        for split in splits:
            for row in load(EXPANSION, split + '.jsonl', expansion_rev):
                row = copy.deepcopy(row)
                messages = row['messages']
                if not messages[0]['content'].startswith(PREFIX7):
                    raise ValueError('expansion row not in PREFIX7 format: ' + str(row.get('lesson_id')))
                gold = _gold(row)
                if _sig_of_gold(gold) in bench_sigs:
                    raise ValueError('expansion overlaps bench: ' + str(row.get('lesson_id')))
                row['family'] = row.get('family') or gold['op']
                row.setdefault('task', 'correct' if 'correct this draft' in messages[0]['content'] else 'solve')
                splits[split].append(row)
                expansion_rows += 1
    else:
        print('V7_EXPANSION_SKIPPED', EXPANSION, flush=True)

    val_sigs = {_sig_of_gold(_gold(r)) for r in splits['validation']}
    attempts = load(V6_ATTEMPTS, 'attempts.jsonl', V6_ATTEMPTS_REV)

    by_id = {}
    try:
        by_id.update({r['id']: r for r in v5_protocol.cases()})
    except Exception:
        pass
    if Path('v6_holdout.jsonl').exists():
        by_id.update({r['id']: r for r in read_jsonl(Path('v6_holdout.jsonl'))})
    by_id.update({r['id']: r for r in bench})
    by_prompt = dict(stripped_prompts)
    examples = _bench_examples()
    for op, args, prompt in examples:
        by_prompt[prompt] = (op, args)
    bench_ops_eff = BENCH_OPS | {r['op'] for r in bench} | {op for op, _a, _p in examples}
    repairs = _repair_rows(attempts, bench_sigs, val_sigs, by_id, by_prompt, bench_ops_eff)
    splits['train'].extend(repairs)
    print('V7_REPAIRS', len(repairs), Counter(r['family'] for r in repairs), flush=True)

    used = {}
    for name, rows in splits.items():
        for row in rows:
            gold = _gold(row)
            sig = _sig_of_gold(gold)
            if sig in bench_sigs:
                raise ValueError('bench signature overlap')
            if used.setdefault(sig, name) != name:
                raise ValueError('validation signature overlap with train')
            computed, _plan = solve(gold['op'], gold['args'])
            if computed != gold:
                raise ValueError('trace does not reproduce via bench-inclusive solve: ' + str(row.get('lesson_id')))
    _publish_v7(splits, bench, sources, len(repairs), expansion_rows)


def train(api, revision):
    if not re.fullmatch(r'[0-9a-f]{40}', revision or ''):
        raise ValueError('train() needs a full 40-hex dataset revision')
    train_v5.DEST = DEST7
    train_v5.ADAPTER = ADAPTER7
    argv = list(sys.argv)
    if len(argv) < 3 or argv[2] != revision:
        sys.argv = [argv[0] if argv else 'train_v7.py', 'train', revision]
    try:
        return train_v5.train(api, DEST7, ADAPTER7)
    finally:
        sys.argv = argv


def _section(key, bench_ids):
    if key in bench_ids:
        return 'bench'
    if key.startswith('blind'):
        return 'blind'
    if key.startswith('v5'):
        return 'new'
    match = re.search(r'(\d+)$', key)
    if match and key.startswith('fresh'):
        return 'transfer' if int(match.group(1)) > 8 else 'familiar'
    return 'other'


def evaluate(api, inputs=None, baseline=(V6_MODEL, V6_MODEL_REV), adapter=ADAPTER7,
             results=RESULTS7, demo=DEMO7, arms=('v6', 'v7')):
    # Copy-adapt of train_v5.evaluate: bench ops in the grammar, PREFIX7 worker
    # prefix, local bench-inclusive scoring, robust section assignment.
    from training.launch_hf_job import follow
    train_v5.PREFIX = PREFIX7
    bench = bench_rows_load()
    bench_ids = {r['id'] for r in bench}
    if inputs is None:
        inputs = v5_protocol.cases() + bench
    index(inputs, 'id')
    examples = _bench_examples()
    ops_eff = BENCH_OPS | {r['op'] for r in bench} | {op for op, _a, _p in examples}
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
        section = _section(key, bench_ids)
        for mode in ('raw', 'final'):
            status = score(r[mode], refs[key])
            summary.setdefault(f'{arm}_{section}_{mode}', Counter())[status] += 1
    if remaining:
        raise ValueError('missing generations')
    report = dict(revision=info.sha, arms=config['arms'], summary=summary)
    print('V7_REPORT', json.dumps(report))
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
