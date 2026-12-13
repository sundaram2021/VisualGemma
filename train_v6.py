"""V6: screen additional operators and compare against frozen V5."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

from director import compile_scene
from director_data import record,render,review
from pipeline import read_jsonl,index,quality_status,digest
from prepare_v2 import sha
from transfer_data import examples
from v5_protocol import solve,cases,PREFIX

ROOT=Path('build/v6')
V5='2bd93107d795f6d2b573264ef96921a3d28d7cb3'
BASE='85833a4bbf11bad0a4c29449357d6ce1119acb86'
DATA='sundaram2021/visualgemma-grounded-v6'
MODEL='sundaram2021/visualgemma-gemma4-e4b-v6-sft'
DEMO='Explain why the probability of blue changes when drawing without replacement. A bag has 4 red and 4 blue counters. The first draw was red. What is the chance of blue on the second draw?'


def questions():
    blind=read_jsonl(Path('v6_holdout.jsonl'))
    if digest(blind)!='bce35ed33ea17226e57929a9ef3ed63f9fbbfedf1899cf5eadeba8b7444cc46d':
        raise ValueError('changed holdout')
    for r in blind:
        if solve(r['op'],r['args'])[0]['trace']!=r['answer']:
            raise ValueError(r['id'])
    return cases()+blind


def candidates():
    counts=Counter()
    held={digest([r['op'],r['args']]) for r in questions()}
    held.add(digest(['draw',['red',4,'blue',4,'red','blue',False]]))
    for op,args,prompt in examples():
        sig=digest([op,args])
        if sig in held:
            continue
        held.add(sig)
        counts[op]+=1
        target,plan=solve(op,args)
        yield dict(id=f'v6-{op}-{counts[op]:02}',family=op,prompt=prompt,program=target,plan=plan,
                   scene='Lesson',target_seconds=15,code=compile_scene(plan),
                   narration=' '.join(s[3] for s in plan['shots']),split='validation' if counts[op]%6==0 else 'train')


def prepare(api):
    from evaluate import consensus
    from train_v5 import DEST,release
    splits={k:read_jsonl(Path(api.hf_hub_download(DEST,k+'.jsonl',repo_type='dataset',revision=V5)))
            for k in ('train','validation')}
    votes=index(read_jsonl(ROOT/'votes.jsonl'),'id')
    receipts=index(read_jsonl(ROOT/'renders.jsonl'),'id')
    counts=Counter()
    for row in candidates():
        key=row['id']
        v=votes[key]
        if v['status']!='accepted':
            continue
        if (not all(consensus(v['votes']).values()) or v['sheet_sha256']!=sha(ROOT/key/'contact.jpg')
                or quality_status(row,digest(row),receipts[key],v)!='accepted'):
            raise ValueError(key)
        counts[row['family']]+=1
        splits[row['split']].append(dict(record(PREFIX+row['prompt'],row['program']),lesson_id=key,
                                        family=row['family'],task='solve'))
    print('V6_ACCEPTED',counts,flush=True)
    if sum(counts.values())<32 or len(counts)!=4 or min(counts.values())<4:
        raise ValueError('insufficient reviewed coverage')
    used={}
    test={digest([r['op'],r['args']]) for r in questions()}
    for name,rows in splits.items():
        for row in rows:
            p=json.loads(row['messages'][1]['content'])
            sig=digest([p['op'],p['args']])
            if sig in test or used.setdefault(sig,name)!=name or solve(p['op'],p['args'])[0]!=p:
                raise ValueError('overlap or bad trace')
    release(splits,questions(),DATA,[V5,sha(ROOT/'votes.jsonl')],'v6')


if __name__=='__main__':
    stage=sys.argv[1]
    if stage=='render': render(ROOT,candidates)
    elif stage=='review': review(ROOT,candidates)
    else:
        from huggingface_hub import HfApi
        import train_v5
        api=HfApi(token=os.environ['HF_TOKEN'])
        if stage=='prepare': prepare(api)
        elif stage=='train': train_v5.train(api,DATA,MODEL)
        elif stage=='eval': train_v5.evaluate(api,questions(),(train_v5.ADAPTER,BASE),MODEL,
                'sundaram2021/visualgemma-v6-results',DEMO,('v5','v6'))
        else: raise SystemExit('unknown stage')
