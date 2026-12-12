"""Measure plan extraction, uncorrected traces, and execution-assisted lessons separately."""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import sys
from concurrent.futures import ThreadPoolExecutor

from grounded import fresh, unpack, solve, compile_scene
from pipeline import read_jsonl,write_jsonl,digest,index,quality_status

ARMS = ('base','sft','dpo')
OUT = Path('build/grounded-eval')


def assemble(raw):
    questions = index(fresh()+read_jsonl(Path('benchmark.jsonl')),'id')
    remaining = {(a,q) for a in ARMS for q in questions}
    rows,scenes = [],{}
    for item in raw:
        key = item['id']
        remaining.remove((item['arm'],key))
        ref = questions[key]
        row = dict(id=key,arm=item['arm'],seconds=item['seconds'],valid=False,consistent=False,
                   section='legacy' if 'op' not in ref else ('seen_skills' if int(key[-2:])<=8 else 'transfer'))
        rows.append(row)
        try:
            result,plan,consistent = unpack(item['raw'])
        except (ValueError,TypeError,IndexError,KeyError,ArithmeticError,RecursionError):
            continue
        scene_id = digest([key,plan])[:24]
        row.update(valid=True,consistent=consistent,scene=scene_id)
        if 'args' in ref:
            row['exact_inputs'] = result['args']==ref['args'] and result['op']==ref['op']
            row['exact_trace'] = row['exact_inputs'] and consistent
        scenes[scene_id] = dict(id=scene_id,scene='Lesson',code=compile_scene(plan),prompt=ref['prompt'],
                                plan=plan,checks=ref['checks'],target_seconds=15,
                                narration=' '.join(s[3] for s in plan['shots']))
    if remaining:
        raise ValueError('incomplete generation batch')
    return rows,scenes


def render():
    from evaluate import isolated_render
    from adjudicate import ANCHORS
    rows,scenes = assemble(read_jsonl(Path('build/attempts.jsonl')))
    OUT.mkdir(parents=True,exist_ok=False)
    anchors = index(read_jsonl(Path('candidates.jsonl')),'id')
    scenes.update({k:anchors[k] for k,_ in ANCHORS})
    def execute(scene):
        return isolated_render(Path('.'),scene,OUT/scene['id'])
    with ThreadPoolExecutor(max_workers=2) as pool:
        receipts = list(pool.map(execute,scenes.values()))
    write_jsonl(OUT/'renders.jsonl',receipts)
    print('valid calls',sum(r['valid'] for r in rows),'unique scenes',len(scenes)-2)


def judge():
    from adjudicate import calibrate
    from evaluate import JUDGES,consensus,sheet,request_review
    import hashlib
    rows,scenes = assemble(read_jsonl(Path('build/attempts.jsonl')))
    renders = index(read_jsonl(OUT/'renders.jsonl'),'id')
    anchors = index(read_jsonl(Path('candidates.jsonl')),'id')
    token = os.environ['NEBIUS_API_KEY']
    for model in JUDGES:
        if not calibrate(model,token,anchors,renders,OUT):
            raise ValueError(f'failed calibration {model}')
    def vote(scene):
        uid = scene['id']
        receipt = renders[uid]
        if digest(scene)!=receipt['fingerprint']:
            raise ValueError('wrong scene')
        if not receipt['success']:
            return uid,'render_failed',{}
        image = sheet(OUT/uid)
        if hashlib.sha256(image).hexdigest()!=receipt['sheet_sha256']:
            raise ValueError('wrong image')
        votes = {}
        for model in JUDGES:
            for attempt in range(2):
                try:
                    votes[model] = request_review(model,token,dict(scene,code=''),receipt,image)
                    break
                except ValueError:
                    if attempt:
                        return uid,'incomplete',{}
        fields = consensus(votes)
        status = quality_status(scene, digest(scene),receipt,dict(receipt,**fields))
        return uid,status,{model:{k:v[k] for k in fields} for model,v in votes.items()}
    with ThreadPoolExecutor(max_workers=5) as pool:
        judged = {uid:(status,fields) for uid,status,fields in pool.map(vote,scenes.values())}
    for row in rows:
        row['status'],row['votes'] = judged.get(row.get('scene'),('invalid',{}))
        row['rendered'] = row['valid'] and renders[row['scene']]['success']
        row['assisted'] = row['status']=='accepted' and row.get('exact_inputs',True)
        row['strict'] = row['assisted'] and row['consistent']
    write_jsonl(Path('build/outcomes.jsonl'),rows)
    summary = {}
    for arm in ARMS:
        for section in ('seen_skills','transfer','legacy'):
            batch = [r for r in rows if r['arm']==arm and r['section']==section]
            metrics = ['valid','consistent','rendered','strict','assisted']
            if section!='legacy': metrics+=['exact_inputs','exact_trace']
            summary[arm+'_'+section] = dict(n=len(batch),seconds=round(sum(r['seconds'] for r in batch)/len(batch),2),
                **{k:sum(bool(r.get(k)) for r in batch) for k in metrics},incomplete=sum(r['status']=='incomplete' for r in batch))
    Path('build/results.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary))


if __name__=='__main__':
    {'render':render,'judge':judge}[sys.argv[1]]()
