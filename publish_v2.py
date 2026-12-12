"""Reconstruct the exact dual-reviewed splits, check Gemma formatting, publish privately."""
import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import random
import shutil
from zipfile import ZipFile

import yaml
from huggingface_hub import HfApi
from transformers import AutoTokenizer

from prepare_v2 import tasks, encode, sha, VALIDATION
from review_v2 import BUNDLE, inputs, verified
from training.train_visualgemma import MODEL, MODEL_REVISION

REPO = 'sundaram2021/visualgemma-sft-v2'
EXPECTED = {
    'train.jsonl': '4b27213793dd401c565993af4ff944b4a3cb323cb306ef41e4b1850a054fb041',
    'validation.jsonl': '1bf6669eb21aa2269c3f55251dca21a9d7b330e10f3e4dc0dde57b269082e3a1',
    'benchmark.jsonl': 'e992717774cf5aa8dda53e00bf548939fc0cad6fac0dae27ee3923b577d6ac27',
    'reviews.jsonl': '7231e8ce4871a87b77d2c5aab16ab704206cb9cba9782dc419ac339f562ae4d0',
}


def reconstruct(evidence, tokenizer):
    samples = list(inputs())
    votes = verified(evidence, samples)
    groups = {}
    for row, _ in samples:
        groups.setdefault(row['family'], []).append(row)
    splits = {'train': [], 'validation': []}
    for family, members in sorted(groups.items()):
        split = 'validation' if family in VALIDATION else 'train'
        # Task positions refer to the original family, before any judge exclusions.
        for i, row in enumerate(sorted(members, key=lambda r:r['id'])):
            for kind, prompt, response in tasks(row, i):
                assistant = encode(response)
                messages = [dict(role='user',content=prompt),dict(role='assistant',content=assistant)]
                n = len(tokenizer.backend_tokenizer.encode(prompt+'\n'+assistant).ids)
                splits[split].append(dict(messages=messages, lesson_id=row['id'], task=kind,
                                          family=family, content_tokens=n))
    # The original package shuffled the complete pool before vision filtering.
    for split, rows in splits.items():
        random.Random(42).shuffle(rows)
        splits[split] = [r for r in rows if votes[r['lesson_id']]['status'] == 'accepted']
    return splits


def profile(tokenizer, rows, config):
    lengths = []
    for row in rows:
        turns = row['messages']
        full = tokenizer.apply_chat_template(turns, tokenize=False, add_generation_prompt=False)
        prompt = tokenizer.apply_chat_template(turns[:1], tokenize=False, add_generation_prompt=True)
        marker = config['assistant_message_template']
        if full.count(marker) != 1 or not prompt.endswith(marker) or not full.startswith(prompt+turns[1]['content']):
            raise ValueError('unexpected chat boundary: '+row['lesson_id'])
        tokens = tokenizer.encode(full, add_special_tokens=False)
        prefix = tokenizer.encode(prompt, add_special_tokens=False)
        if tokens[:len(prefix)] != prefix or len(tokens) <= len(prefix) or len(tokens)>config['max_length']:
            raise ValueError('bad token boundary or truncation: '+row['lesson_id'])
        lengths.append(len(tokens))
    return dict(rows=len(rows), lessons=len({r['lesson_id'] for r in rows}),
                tasks=Counter(r['task'] for r in rows), tokens=sum(lengths), max_length=max(lengths),
                p95=sorted(lengths)[math.ceil(.95*len(lengths))-1])


def prepare(evidence, out):
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REVISION,token=False)
    splits = reconstruct(evidence, tokenizer)
    train, val = splits['train'], splits['validation']
    if {r['family'] for r in train} & {r['family'] for r in val}:
        raise ValueError('split overlap')
    config = yaml.safe_load(Path('training/sft.yaml').read_bytes())
    steps = math.ceil(len(train)/8)
    config.update(gradient_accumulation_steps=8, learning_rate=5e-5, warmup_steps=math.ceil(steps*.1),
                  max_steps=2*steps, eval_strategy='steps', eval_steps=steps, save_steps=steps,
                  save_total_limit=2, per_device_eval_batch_size=1, prediction_loss_only=True,
                  load_best_model_at_end=True, metric_for_best_model='eval_loss', greater_is_better=False)
    profiles = {k:profile(tokenizer,rows,config) for k,rows in splits.items()}
    print('GEMMA_FORMATTED', json.dumps(profiles),flush=True)
    (out/'training').mkdir(parents=True,exist_ok=False)
    for name,rows in splits.items():
        (out/(name+'.jsonl')).write_bytes(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows).encode())
    from pipeline import read_jsonl
    benchmark = read_jsonl(Path('benchmark.jsonl'))
    (out/'benchmark.jsonl').write_bytes(''.join(encode(r)+'\n' for r in benchmark).encode())
    for name in ('controls.json','reviews.jsonl','summary.json'):
        shutil.copyfile(evidence/name,out/name)
    for name,expected in EXPECTED.items():
        if sha(out/name) != expected:
            raise ValueError(f'{name} differs from reviewed freeze: {sha(out/name)}')
    ids = {r['lesson_id'] for rows in splits.values() for r in rows}
    with ZipFile(BUNDLE) as source, ZipFile(out/'sheets.zip','w') as target:
        labels = [json.loads(line) for line in source.read('labels.jsonl').splitlines()]
        labels = [dict(r,review='dual_vision_pass') for r in labels if r['id'] in ids]
        for key in sorted(ids):
            target.writestr(source.getinfo(key+'.jpg'),source.read(key+'.jpg'))
    (out/'labels.jsonl').write_bytes(''.join(encode(r)+'\n' for r in labels).encode())
    for name in ['train_visualgemma.py','bootstrap_halo.sh']:
        (out/'training'/name).write_bytes((Path('training')/name).read_bytes().replace(b'\r\n',b'\n'))
    (out/'training/sft.yaml').write_bytes(yaml.safe_dump(config).encode())
    (out/'README.md').write_bytes(b'''---
configs:
- config_name: default
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: validation.jsonl
---
# VisualGemma SFT v2

1,394 tasks from 446 original short lessons; 284 validation tasks from 91 other
lessons in six held-out families. Use only the messages field for SFT.
The 12 benchmark prompts are reserved for final evaluation.
Gemma 3 and Kimi independently screened three stable frames and the written
script per lesson. Only unanimous passes were kept. Reviews include exclusions.
These are procedural variations, not independent videos per task. No audio or
full-motion verification. Repair and layout faults are synthetic.
''')
    manifest = dict(version='v2-reviewed',accepted_rows=len(train),validation_rows=len(val),
                    train_sha256=EXPECTED['train.jsonl'],validation_sha256=EXPECTED['validation.jsonl'],
                    training_families=sorted({r['family'] for r in train}),benchmark_rows=len(benchmark),
                    tokenizer=MODEL_REVISION,review_run=48933190828,profiles=profiles,
                    hashes={p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file()})
    (out/'manifest.json').write_bytes(json.dumps(manifest,indent=2).encode())


def publish(folder, repo=REPO):
    api = HfApi(token=os.environ['HF_TOKEN'])
    api.create_repo(repo,repo_type='dataset',private=True,exist_ok=True)
    info = api.dataset_info(repo)
    if not info.private:
        raise ValueError('destination must be private')
    if any(f.rfilename != '.gitattributes' for f in info.siblings):
        revision = info.sha  # Only permit byte-identical verification reruns.
    else:
        revision = api.upload_folder(folder_path=folder,repo_id=repo,repo_type='dataset',
            commit_message='Freeze dual-reviewed splits and Halo recipe').oid
    for path in folder.rglob('*'):
        if path.is_file():
            name = path.relative_to(folder).as_posix()
            remote = api.hf_hub_download(repo,name,repo_type='dataset',revision=revision,force_download=True)
            if sha(Path(remote)) != sha(path):
                raise ValueError('remote mismatch: '+name)
    print('PRIVATE_DATASET_VERIFIED',repo,revision,flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish',action='store_true')
    parser.add_argument('--out',type=Path,default=Path('build/hf-v2'))
    args = parser.parse_args()
    if args.publish:
        publish(args.out)
    else:
        prepare(Path('build/dual-complete'),args.out)
