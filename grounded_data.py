"""Construct v4 semantic repair targets and preference pairs from reviewed scenes."""
from collections import Counter
from pathlib import Path
import json
import math
import random
import shutil
import sys

from director_data import render, review, record
from grounded import PROMPT, training_rows, negative, unpack, fresh
from pipeline import read_jsonl, index, write_jsonl, digest, quality_status
from prepare_v2 import sha

REPO = 'sundaram2021/visualgemma-grounded-v4'
OUT = Path('build/v4')


def export():
    import yaml
    from evaluate import consensus
    from publish_v2 import profile,AutoTokenizer,MODEL,MODEL_REVISION
    votes = index(read_jsonl(OUT/'votes.jsonl'),'id')
    receipts = index(read_jsonl(OUT/'renders.jsonl'),'id')
    train, val, pairs = [], [], []
    counts = Counter()
    for row in training_rows():
        uid = row['id']
        v = votes[uid]
        if v['status']!='accepted':
            continue
        if (not all(consensus(v['votes']).values()) or v['sheet_sha256']!=sha(OUT/uid/'contact.jpg')
            or quality_status(row,digest(row),receipts[uid],v)!='accepted'):
            raise ValueError(uid)
        counts[row['family']]+=1
        prompt = PROMPT+row['prompt']
        answer = row['program']
        meta = dict(lesson_id=uid,family=row['family'])
        sample = dict(record(prompt,answer),**meta,task='solve')
        if row['split']=='validation':
            val.append(sample)
            continue
        train.append(sample)
        bad = negative(row)
        corrected,plan,valid = unpack(json.dumps(bad))
        if valid or corrected!=answer or plan!=row['plan']:
            raise ValueError('unverified semantic error')
        repair = prompt+'\nCorrect the first incorrect step in this draft and return the entire corrected object: '+json.dumps(bad)
        train.append(dict(record(repair,answer),**meta,task='correct'))
        pairs.append(dict(prompt=sample['messages'][:1],chosen=sample['messages'][1:],
                          rejected=record(prompt,bad)['messages'][1:]))
    print('Verified training pairs',len(pairs),'validation',len(val),dict(counts),flush=True)
    if len(pairs)<64 or len(val)<8 or len(counts)!=8 or min(counts.values())<4:
        raise ValueError('coverage below threshold')
    random.Random(42).shuffle(train)
    dest = Path('build/v4-release')
    (dest/'training').mkdir(parents=True)
    for name,rows in [('train',train),('validation',val),('preference',pairs)]:
        write_jsonl(dest/(name+'.jsonl'),rows)
    for name in ['votes.jsonl','renders.jsonl']:
        shutil.copyfile(OUT/name,dest/name)
    for path in ['benchmark.jsonl','fresh.jsonl','training/train_visualgemma.py','training/halo_dpo.py',
                 'grounded.py','director.py','visual_ops.py','trace_ops.py']:
        shutil.copyfile(path,dest/path)
    config = yaml.safe_load(Path('training/sft.yaml').read_bytes())
    steps = math.ceil(len(train)/4)
    config.update(max_length=1024,learning_rate=5e-5,max_steps=steps*2,warmup_steps=max(2,steps//10),
                  save_steps=steps,eval_steps=steps,eval_strategy='steps',save_total_limit=2,
                  prediction_loss_only=True,per_device_eval_batch_size=1,load_best_model_at_end=True,
                  metric_for_best_model='eval_loss',greater_is_better=False)
    (dest/'training/sft.yaml').write_text(yaml.safe_dump(config))
    tokenizer = AutoTokenizer.from_pretrained(MODEL,revision=MODEL_REVISION,token=False)
    manifest = dict(version='v4-grounded',training_families=sorted(counts),accepted_rows=len(train),
                    validation_rows=len(val),benchmark_rows=12,train_sha256=sha(dest/'train.jsonl'),
                    validation_sha256=sha(dest/'validation.jsonl'),pairs_sha256=sha(dest/'preference.jsonl'),
                    train=profile(tokenizer,train,config),validation=profile(tokenizer,val,config),
                    fresh_sha=digest(fresh()))
    (dest/'manifest.json').write_text(json.dumps(manifest,indent=2))
    (dest/'README.md').write_text('''---
configs:
- config_name: default
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: validation.jsonl
---
# VisualGemma V4
Original bounded programs with two-judge screening of rendered reference scenes.
Training includes solve and repair views. Preference negatives are synthetic single-step
faults checked by execution. Validation holds out inputs within skills. Fresh tests include
untrained skills, with symbolic operators provided to all arms. No audio evaluation.
''')
    print(json.dumps(manifest))


if __name__=='__main__':
    action=sys.argv[1]
    if action=='render': render(OUT,training_rows)
    elif action=='review': review(OUT,training_rows)
    elif action=='export': export()
    elif action=='publish':
        from publish_v2 import publish
        publish(Path('build/v4-release'),REPO)
