"""Screen new V5 lessons and mine only non-benchmark V4 SFT drafts."""
import base64
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys

from director import compile_scene
from director_data import record, render, review
from pipeline import digest, index, read_jsonl, write_jsonl, quality_status
import v5_skills as skills

OUT = Path('build/v5')
ATTEMPTS = 'sundaram2021/visualgemma-v5-mining'


def candidates():
    counts = Counter()
    for op,args,prompt in skills.examples():
        counts[op]+=1
        trace,plan=skills.solve(op,args)
        yield dict(id=f'{op}-{counts[op]:02}',family=op,prompt=prompt,plan=plan,
                   program=dict(op=op,args=args,trace=trace),scene='Lesson',target_seconds=15,
                   narration=' '.join(s[3] for s in plan['shots']),code=compile_scene(plan),
                   split='validation' if counts[op] in (4,9) else 'train')


def mine():
    from huggingface_hub import HfApi
    from training.launch_hf_job import follow
    from training.v4_job import SFT, SFT_REV
    MODEL='google/gemma-4-E4B-it'
    MODEL_REVISION='4ecc2ba63bcac23ba4a767fc87025b1450f84c9c'
    api=HfApi(token=os.environ['HF_TOKEN'])
    if not api.repo_exists(ATTEMPTS,repo_type='dataset'):
        # Only send training prompts and opaque IDs to the worker, never gold traces.
        requests=[(r['id'],skills.INSTRUCTION+r['prompt']) for r in candidates() if r['split']=='train']
        payload=base64.b64encode(json.dumps(requests).encode()).decode()
        bootstrap=Path('training/bootstrap_halo.sh').read_text().split('python -c "import os,runpy;')[0]
        job=api.run_job(image='nvcr.io/nvidia/pytorch:26.03-py3',flavor='h200',timeout=1200,
            env=dict(VG_MODEL=MODEL,VG_BASE=MODEL_REVISION,VG_SFT=SFT,VG_REV=SFT_REV,VG_OUTPUT=ATTEMPTS),
            secrets={'HF_TOKEN':os.environ['HF_TOKEN']},
            command=['bash','-c',bootstrap+"\npython - <<'PY'\n"+Path('training/v5_drafts.py').read_text().replace('DRAFT_PAYLOAD',payload)+"\nPY\n"])
        print('HF_JOB',job.id,flush=True)
        follow(api,job.id,65,20)
    info=api.dataset_info(ATTEMPTS)
    if not info.private:
        raise ValueError('expected private drafts')
    path=api.hf_hub_download(ATTEMPTS,'drafts.jsonl',repo_type='dataset',revision=info.sha)
    rows=index(read_jsonl(Path(path)),'id')
    if set(rows)!={r['id'] for r in candidates() if r['split']=='train'}:
        raise ValueError('missing drafts')
    print('DRAFT_REVISION',info.sha,flush=True)
    return rows,info.sha


def classify(draft, expected):
    try:
        obj=json.loads(draft)
    except (ValueError,TypeError):
        return 'invalid'
    if (not isinstance(obj,dict) or set(obj)!={'op','args','trace'} or type(obj['trace']) is not list
            or not obj['trace'] or not all(type(x) is str for x in obj['trace'])):
        return 'invalid'
    if obj['op']!=expected['op'] or digest(obj['args'])!=digest(expected['args']):
        return 'operands'
    if obj['trace']==expected['trace']:
        return 'correct'
    # Equivalent number representations or a different breakdown are not negatives.
    from fractions import Fraction
    if len(obj['trace'])!=len(expected['trace']):
        return 'ambiguous'
    try:
        if any(Fraction(x)!=Fraction(y) for x,y in zip(obj['trace'],expected['trace'])):
            return 'numeric_error'
    except (ValueError,ZeroDivisionError):
        pass
    return 'ambiguous'


def export():
    from evaluate import consensus
    from publish_v2 import publish
    from training.v4_job import SFT_REV
    drafts,revision=mine()
    votes=index(read_jsonl(OUT/'votes.jsonl'),'id')
    receipts=index(read_jsonl(OUT/'renders.jsonl'),'id')
    files={k:[] for k in ('train','validation','preference','repair','ledger')}
    stats=Counter()
    for row in candidates():
        uid=row['id']
        v=votes[uid]
        if v['status']!='accepted':
            stats['held']+=1
            continue
        if (not all(consensus(v['votes']).values()) or quality_status(row,digest(row),receipts[uid],v)!='accepted'
                or hashlib.sha256((OUT/uid/'contact.jpg').read_bytes()).hexdigest()!=v['sheet_sha256']):
            raise ValueError('invalid render evidence')
        question=skills.INSTRUCTION+row['prompt']
        target=row['program']
        sample=dict(record(question,target),family=row['family'],lesson_id=uid)
        files[row['split']].append(sample)
        files['ledger'].append(dict(v,split=row['split']))
        if row['split']=='validation':
            continue
        draft=drafts[uid]
        if draft['sft']!=SFT_REV or hashlib.sha256(question.encode()).hexdigest()!=draft['prompt_sha256']:
            raise ValueError('stale generation')
        raw=draft['raw']
        reason=classify(raw,target)
        stats[reason]+=1
        if reason=='numeric_error':
            files['preference'].append(dict(prompt=sample['messages'][:1],chosen=sample['messages'][1:],
                                            rejected=[dict(role='assistant',content=raw)]))
        if reason in ('numeric_error','invalid') and raw.strip() and not any(t in raw for t in ('<|','|>')):
            files['repair'].append(dict(record(question+'\nCheck and correct this draft: '+raw,target),lesson_id=uid))
    dest=Path('build/v5-release')
    dest.mkdir(parents=True,exist_ok=False)
    if not files['train'] or not files['validation']:
        raise ValueError('missing reviewed split')
    for k,rows in files.items():
        if rows: write_jsonl(dest/(k+'.jsonl'),rows)
    summary=dict(draft_revision=revision,model=SFT_REV,counts={k:len(v) for k,v in files.items()},stages=stats)
    print('V5_SCREEN',json.dumps(summary),flush=True)
    (dest/'manifest.json').write_text(json.dumps(summary,indent=2))
    (dest/'README.md').write_text('''---
configs:
- config_name: default
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: validation.jsonl
---
Original V5 extension, not a standalone training recipe. Only accepted scenes included.
Natural draft failures come from V4 SFT on training inputs. Ambiguous failures are excluded from repair pairs.
''')
    publish(dest,'sundaram2021/visualgemma-v5-extension')


if __name__=='__main__':
    {'render':lambda:render(OUT,candidates),'review':lambda:review(OUT,candidates),
     'mine':mine,'export':export}[sys.argv[1]]()
