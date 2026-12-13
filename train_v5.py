"""Prepare pinned V4+V5 data, launch Halo, or run a paired evaluation."""
import base64
from collections import Counter
import json
import math
import os
from pathlib import Path
import random
import shutil
import sys

from pipeline import digest, read_jsonl, write_jsonl, index
from prepare_v2 import sha
from training.v4_job import DATA, REV, SFT, SFT_REV
from v5_protocol import PREFIX, DEMO, cases, score, solve
import v5_skills
import trace_ops
import visual_ops

EXT = 'sundaram2021/visualgemma-v5-extension'
EXT_REV = 'ea3e1b54adf9d0324431690e81dbe4153fa681f8'
DEST = 'sundaram2021/visualgemma-grounded-v5'
ADAPTER = 'sundaram2021/visualgemma-gemma4-e4b-v5-sft'
RESULTS = 'sundaram2021/visualgemma-v5-results'


def prepare(api):
    from publish_v2 import publish, profile, AutoTokenizer, MODEL, MODEL_REVISION
    import yaml
    inputs = cases()
    held = {digest([x['op'],x['args']]) for x in inputs}
    held.add(digest(['discount',[80,25]]))
    used = {}
    def load(repo, filename):
        revision = EXT_REV if repo == EXT else REV
        return read_jsonl(Path(api.hf_hub_download(repo,filename,repo_type='dataset',revision=revision)))
    ledger=index(load(EXT,'ledger.jsonl'),'id')
    splits={'train':[], 'validation':[]}
    for split in splits:
        for repo in (DATA,EXT):
            rows=load(repo,split+'.jsonl')
            if repo==EXT and split=='train':
                rows+=load(repo,'repair.jsonl')
            for row in rows:
                messages=row['messages']
                gold=json.loads(messages[1]['content'])
                signature=digest([gold['op'],gold['args']])
                if signature in held or used.setdefault(signature,split)!=split:
                    raise ValueError('test or validation overlap')
                if solve(gold['op'],gold['args'])[0]!=gold:
                    raise ValueError('trace does not reproduce')
                if repo==EXT:
                    entry=ledger[row['lesson_id']]
                    if entry['split']!=split or entry['status']!='accepted':
                        raise ValueError('unapproved lesson')
                old=v5_skills.INSTRUCTION if repo==EXT else __import__('grounded').PROMPT
                if not messages[0]['content'].startswith(old):
                    raise ValueError('unexpected prompt')
                messages[0]['content']=PREFIX+messages[0]['content'][len(old):]
                splits[split].append(dict(messages=messages, family=gold['op'],lesson_id=row['lesson_id'],
                   task=row.get('task','correct' if 'correct this draft' in messages[0]['content'] else 'solve')))
    train,val=splits.values()
    if (len(train),len(val))!=(245,23):
        raise ValueError('unexpected release size')
    release(splits, inputs, DEST, [REV,EXT_REV], 'v5')


def release(splits,inputs,destination,sources,version):
    from publish_v2 import publish, profile, AutoTokenizer, MODEL, MODEL_REVISION
    import yaml
    train,val=splits.values()
    random.Random(42).shuffle(train)
    folder=Path('build/combined-'+version)
    (folder/'training').mkdir(parents=True)
    for split,rows in splits.items():
        write_jsonl(folder/(split+'.jsonl'),rows)
    for file in ('benchmark.jsonl','fresh.jsonl','v5_holdout.jsonl','training/train_visualgemma.py','training/bootstrap_halo.sh'):
        shutil.copyfile(file,folder/file)
    config=yaml.safe_load(Path('training/sft.yaml').read_bytes())
    steps=math.ceil(len(train)/4)
    config.update(max_steps=steps*2,max_length=1536,warmup_steps=6,learning_rate=5e-5,
                  save_steps=steps,eval_steps=steps,save_total_limit=2,eval_strategy='steps',
                  prediction_loss_only=True,per_device_eval_batch_size=1,load_best_model_at_end=True,
                  metric_for_best_model='eval_loss',greater_is_better=False)
    (folder/'training/sft.yaml').write_text(yaml.safe_dump(config))
    tok=AutoTokenizer.from_pretrained(MODEL,revision=MODEL_REVISION,token=False)
    if version=='v6':
        shutil.copyfile('v6_holdout.jsonl',folder/'v6_holdout.jsonl')
        shutil.copyfile('build/v6/votes.jsonl',folder/'extension-votes.jsonl')
    manifest=dict(version=version+'-grounded',sources=sources,training_families=sorted({x['family'] for x in train}),
        train_sha256=sha(folder/'train.jsonl'), validation_sha256=sha(folder/'validation.jsonl'),
        accepted_rows=len(train),validation_rows=len(val),benchmark_rows=12,holdout=digest(inputs),
        train=profile(tok,train,config),validation=profile(tok,val,config))
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
    (folder/'README.md').write_text(f'''---
configs:
- config_name: default
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: validation.jsonl
---
# VisualGemma {version.upper()} grounded
V4 and reviewed V5 extension. Includes 27 real malformed draft repair tasks.
Validation is held out by lesson, not by skill. Only train.jsonl is for optimization.
''')
    print('PROFILE',json.dumps(manifest),flush=True)
    publish(folder,destination)


def train(api, dataset=DEST, adapter=ADAPTER):
    import subprocess
    import re
    if api.repo_exists(adapter):
        info=api.model_info(adapter)
        if info.private and {'adapter_config.json','adapter_model.safetensors'} <= {x.rfilename for x in info.siblings}:
            card=Path(api.hf_hub_download(adapter,'README.md',revision=info.sha)).read_text()
            if sys.argv[2] in card:
                print('Reusing verified adapter',info.sha)
                return
        raise ValueError('unexpected existing adapter')
    job=subprocess.run([sys.executable,'training/launch_hf_job.py','--dataset',dataset,'--revision',sys.argv[2],
                        '--adapter',adapter,'--verify-repo',adapter,'--poll-seconds','20'],capture_output=True,text=True)
    print(job.stdout,job.stderr,flush=True)
    match=re.search(r'launched job id=([a-f0-9]+)',job.stdout)
    if match:
        for line in api.fetch_job_logs(job_id=match[1]):
            if 'HALO_SELECTED' in line or 'eval_loss' in line or 'train_loss' in line:
                print(line[-500:])
    job.check_returncode()


def evaluate(api,inputs=None,baseline=(SFT,SFT_REV),adapter=ADAPTER,results=RESULTS,demo=DEMO,arms=('v4','v5')):
    from training.launch_hf_job import follow
    inputs=inputs or cases()
    prompts=[(r['id'],r['prompt']) for r in inputs]+[('demo',demo)]
    config=dict(prompts=prompts, prefix=PREFIX, ops=sorted(trace_ops.OPS|visual_ops.OPS|v5_skills.OPS),
        arms={arms[0]:list(baseline),arms[1]:[adapter,api.model_info(adapter).sha]})
    code=Path('training/bootstrap_halo.sh').read_text().split('python -c "import os,runpy;')[0]
    code+='\ncd /tmp\n'
    for name,data in [('constrained.py',Path('constrained.py').read_bytes()),('inputs.json',json.dumps(config).encode())]:
        code+=f'echo {base64.b64encode(data).decode()} | base64 -d > {name}\n'
    code+="python - <<'PY'\n"+Path('training/v5_eval.py').read_text()+"\nPY\n"
    if not api.repo_exists(results,repo_type='dataset'):
        job=api.run_job(image='nvcr.io/nvidia/pytorch:26.03-py3',flavor='h200',timeout=1800,
            command=['bash','-c',code],secrets={'HF_TOKEN':os.environ['HF_TOKEN']},env={'VG_OUTPUT':results})
        print('EVAL_JOB',job.id,flush=True)
        follow(api,job.id,95,20)
    info=api.dataset_info(results)
    rows=read_jsonl(Path(api.hf_hub_download(results,'attempts.jsonl',repo_type='dataset',revision=info.sha)))
    refs=index(inputs,'id')
    remaining={(arm,key) for arm in config['arms'] for key,_ in prompts}
    summary={}
    out=Path('build/measure')
    out.mkdir(parents=True,exist_ok=True)
    for r in rows:
        key,arm=r['id'],r['arm']
        remaining.remove((arm,key))
        if r['revision']!=config['arms'][arm][1] or r['prompt']!=dict(prompts)[key]:
            raise ValueError('stale evidence')
        if key=='demo':
            if arm==arms[1]:
                (out/'demo.json').write_text(json.dumps(r,indent=2))
            continue
        section='blind' if key.startswith('blind') else 'new' if key.startswith('v5') else ('transfer' if int(key[-2:])>8 else 'familiar')
        for mode in ('raw','final'):
            status=score(r[mode],refs[key])
            summary.setdefault(f'{arm}_{section}_{mode}',Counter())[status]+=1
    if remaining:
        raise ValueError('missing generations')
    report=dict(revision=info.sha,arms=config['arms'],summary=summary)
    print('V5_REPORT',json.dumps(report))
    (out/'scores.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    from huggingface_hub import HfApi
    {'prepare':prepare,'train':train,'evaluate':evaluate}[sys.argv[1]](HfApi(token=os.environ['HF_TOKEN']))
