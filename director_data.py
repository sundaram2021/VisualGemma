"""Original v3 visual programs, independent of the benchmark."""
from collections import Counter
import json
from pathlib import Path
import random
import shutil

from director import INSTRUCTION, compile_scene, parse, validate
from pipeline import digest, read_jsonl, write_jsonl, index, quality_status

HELD = {'range','doubling','remainders'}


def examples(i):
    a, b, c = i+2, i%4+2, i%3+1
    data = [a,b,c,a+b]
    def cards(values, cap, speech):
        return ['cards',list(map(str,values)),cap,speech]
    def eq(formula, speech):
        return ['equation',[formula],'Result',speech]
    yield 'range', f'Animate finding the range of {data}.', [
        ['bars',data,'Compare the heights','The tallest and shortest bars determine the range.'],
        cards([min(data),max(data)],'Keep the extremes','Keep only these two extremes.'),
        eq(f'{max(data)} - {min(data)} = {max(data)-min(data)}','Subtract the minimum from the maximum.')]
    yield 'doubling', f'Visually double {a} twice. Explain the total growth factor.',[
        cards([a],'Start with one group','Start with one group.'),
        ['bars',[a,a*2,a*4],'Double at every step','Each successive bar is twice as tall.'],
        eq(f'{a} x 4 = {4*a}','Two doublings multiply the original by four.')]
    yield 'remainders', f'Explain integer division of {a*5+b%5} by 5, including leftover units.',[
        cards([a*5+b%5,5],'Dividend and group size','Divide the total into groups of five.'),
        ['equation',[f'{5*a} = {a} x 5'],'Complete groups',f'We can make {a} complete groups.'],
        eq(f'{a*5+b%5} - {5*a} = {b%5}',f'The remainder is {b%5}.')]
    yield 'sum', f'Show how to total these four daily counts: {data}.',[
        ['bars',data,'Four daily counts','Each bar shows a separate day.'],
        cards([a+b,c+a+b],'Pair adjacent counts','Add the first pair and the second pair separately.'),
        eq(f'{a+b} + {c+a+b} = {sum(data)}',f'The four days total {sum(data)}.')]
    length = 3 + i%4
    names = [chr(65+i+j) for j in range(length)]
    yield 'fifo', f'Animate a queue holding {names} front first. Serve two customers, in order.',[
        ['chain',names,'Front at left','The earliest arrival stands at the front.'],
        ['chain',names[1:],f'Serve {names[0]} first',f'{names[0]} leaves first. Everyone else moves forward.'],
        ['chain',names[2:],f'Serve {names[1]} next',f'{names[1]} leaves next. {names[2]} now leads the queue.']]
    yield 'pipeline',f'Pass {a} through add {b}, then multiply by {c+1}. Show the intermediate value.',[
        ['chain',[str(a),f'+{b}',f'x{c+1}'],'Two operations','First add, then multiply the result.'],
        ['equation',[f'{a} + {b} = {a+b}'],'Step one',f'Addition produces {a+b}.'],
        eq(f'{a+b} x {c+1} = {(a+b)*(c+1)}',f'Multiplication gives {(a+b)*(c+1)}.')]
    colors = ['red','green','blue','yellow','purple','orange']
    x, y = colors[i%6],colors[(i+2)%6]
    items = [x]*b + [y]*c
    yield 'grouping',f'Organize {b} {x} and {c} {y} counters by color and compare counts.',[
        ['dots',items,'Two color groups','Count each group separately.'],
        ['bars',[b,c],f'{x}: {b}   {y}: {c}','Bar height shows the size of each group.'],
        eq(f'{max(b,c)} - {min(b,c)} = {abs(b-c)}',f'The counts differ by {abs(b-c)}.')]
    yield 'partition',f'Show how to split {b+c} {x} counters into groups of {b} and {c}.',[
        ['dots',[x]*(b+c),f'{b+c} counters','Start with the full collection.'],
        ['dots',items,f'Highlight {c} in {y}',f'Change the last {c} counters to {y}.'],
        eq(f'{b} + {c} = {b+c}','Recombining both groups restores the total.')]
    slope, shift = b-1, i-5
    pts = [[j,slope*j+shift] for j in range(3)]
    yield 'affine', f'Plot y={slope}x{shift:+} and show how to find the value at x=2.',[
        ['plot',[slope,shift,pts[0]],f'Intercept = {shift}','The intercept is the value at zero.'],
        ['plot',[slope,shift,*pts],f'Rise per unit = {slope}',f'Each unit step increases the output by {slope}.'],
        eq(f'y = {slope} x 2 {shift:+} = {pts[-1][1]}',f'The value at two is {pts[-1][1]}.')]
    yield 'reflection', f'Illustrate reflection of the point ({a},{b}) across the horizontal axis.',[
        ['plot',[0,0,[a,b]],'Blue line: y = 0',f'The point starts {b} units above the axis.'],
        ['plot',[0,0,[a,b],[a,-b]],'Equal distances on opposite sides','Reflection preserves the horizontal coordinate and flips the vertical sign.'],
        eq(f'({a}, {b}) becomes ({a}, {-b})',f'The new vertical coordinate is negative {b}.')]
    arr = [a+b,a]
    yield 'swap', f'Illustrate a compare-and-swap on {arr}. Put the smaller number on the left.',[
        cards(arr,'Initial pair',f'The left value is {a+b}. The right value is {a}.'),
        ['equation',[f'{a+b} > {a}'],'Compare the pair',f'{a+b} is greater than {a}. We need to swap.'],
        cards(sorted(arr),'Pair after one swap',f'Now {a} is left and {a+b} is right.')]
    word = format(a*3,'06b')
    yield 'bits',f'Explain the decimal value of the unsigned binary word {word}.',[
        cards(word,'Binary digits','Read the bits with the smallest weight on the right.'),
        cards([32,16,8,4,2,1],'Positional weights','Only positions containing one contribute.'),
        eq(' + '.join(str(2**j) for j,bit in enumerate(word[::-1]) if bit=='1')+f' = {a*3}',f'The decimal value is {a*3}.')]
    yield 'undo', f'Solve {b}x + {c} = {a*b+c}, showing both inverse operations.',[
        ['equation',[f'{b}x + {c} = {a*b+c}'],'Balance both sides','Undo addition before undoing multiplication.'],
        ['equation',[f'{b}x = {a*b+c} - {c} = {a*b}'],f'Subtract {c}',f'Subtract {c} from each side.'],
        eq(f'x = {a*b} / {b} = {a}',f'Divide both sides by {b} to get {a}.')]
    yield 'stack',f'Build a stack by pushing {names} in this order. Pop twice, then push Z.',[
        cards(names,'Top at right','Push each item onto the right end.'),
        cards(names[:-1],f'Pop returns {names[-1]}','The most recent item comes off first.'),
        cards(names[:-2],f'Pop returns {names[-2]}',f'The second pop returns {names[-2]}.'),
        cards(names[:-2]+['Z'],'Push Z','Z becomes the new top.')]
    yield 'prefix',f'Build running sums for {data}.',[
        cards(data,'Original values','Start with the first value.'),
        cards([a,a+b,a+b+c],'First three running sums','Add each new entry to the previous total.'),
        ['bars',[a,a+b,a+b+c,sum(data)],f'Final total: {sum(data)}','The last bar includes all four values.']]


def candidates():
    for i in range(12):
        for family, prompt, shots in examples(i):
            plan = validate(dict(title=family.title(), shots=shots))
            yield dict(id=f'{family}-{i:02}',family=family,prompt=prompt,plan=plan,
                       narration=' '.join(s[3] for s in shots),code=compile_scene(plan),
                       scene='Lesson',target_seconds=15)


def render(out, pool_rows=candidates):
    from render_pilot import render_one
    from concurrent.futures import ThreadPoolExecutor
    rows = list(pool_rows()) + [x for x in read_jsonl(Path('candidates.jsonl'))
                                 if x['id'] in ('coin-relative-frequency','stack-push-pop')]
    out.mkdir(parents=True,exist_ok=True)
    prior = index(read_jsonl(out/'renders.jsonl'),'id') if (out/'renders.jsonl').exists() else {}
    def render_changed(row):
        folder = out/row['id']
        if prior.get(row['id'],{}).get('fingerprint') == digest(row) and (folder/'contact.jpg').exists():
            return prior[row['id']]
        if folder.exists():
            shutil.rmtree(folder)
        return render_one(row,folder)
    with ThreadPoolExecutor(max_workers=3) as pool:
        receipts = list(pool.map(render_changed,rows))
    write_jsonl(out/'renders.jsonl',receipts)
    print('rendered',sum(r['success'] for r in receipts),'including two controls')


def review(out, pool_rows=candidates):
    import os
    from concurrent.futures import ThreadPoolExecutor
    from adjudicate import calibrate
    from judge_curriculum import request_review
    from evaluate import JUDGES, consensus
    from prepare_v2 import sha
    key = os.environ['NEBIUS_API_KEY']
    renders = index(read_jsonl(out/'renders.jsonl'),'id')
    previous = index(read_jsonl(out/'votes.jsonl'),'id') if (out/'votes.jsonl').exists() else {}
    anchors = index(read_jsonl(Path('candidates.jsonl')),'id')
    for model in JUDGES:
        if not calibrate(model,key,anchors,renders,out):
            raise ValueError('failed controls: '+model)

    def judge(row):
        uid = row['id']
        receipt = renders[uid]
        if not receipt['success'] or digest(row)!=receipt['fingerprint']:
            return {'id':uid,'status':'render_failed'}
        path = out/uid/'contact.jpg'
        old = previous.get(uid,{})
        if old.get('fingerprint') == digest(row) and old.get('sheet_sha256') == sha(path):
            return old
        votes = {}
        for model in JUDGES:
            try:
                votes[model] = request_review(model,key,dict(row,code=''),receipt,path.read_bytes())
            except ValueError:
                return dict(id=uid,status='incomplete',votes=votes)
        evidence = dict(id=uid,votes=votes, sheet_sha256=sha(path), fingerprint=digest(row),
                        video_sha256=receipt['video_sha256'],**consensus(votes))
        return dict(evidence,status=quality_status(row,digest(row),receipt,evidence))

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(judge,pool_rows()))
    write_jsonl(out/'votes.jsonl',results)
    print(Counter(x['status'] for x in results))


def record(prompt, plan):
    return {'messages':[dict(role='user',content=prompt),dict(role='assistant',content=json.dumps(plan,ensure_ascii=False))]}


def export(out):
    from evaluate import consensus
    from prepare_v2 import sha
    import yaml
    from transformers import AutoTokenizer
    from training.train_visualgemma import MODEL, MODEL_REVISION
    from publish_v2 import profile
    votes = index(read_jsonl(out/'votes.jsonl'),'id')
    receipts = index(read_jsonl(out/'renders.jsonl'),'id')
    train, validation, pairs, counts = [], [], [], Counter()
    for row in candidates():
        uid, family = row['id'],row['family']
        v = votes[uid]
        if v['status']!='accepted':
            continue
        if (not all(consensus(v['votes']).values()) or v['sheet_sha256']!=sha(out/uid/'contact.jpg')
                or quality_status(row,digest(row),receipts[uid],v)!='accepted'):
            raise ValueError(uid)
        prompt = INSTRUCTION+row['prompt']
        example = dict(record(prompt,row['plan']),lesson_id=uid,task='direct',family=family)
        counts[family]+=1
        if family in HELD:
            validation.append(example)
            continue
        train.append(example)
        # Construct exactly one reversible fault in a verified target. Test both
        # the strict rejection and the repaired scene's identity before saving.
        correct = example['messages'][1]['content']
        broken = '```json\n'+correct+'\n```'
        if family in ('grouping','partition'):
            variant = json.loads(correct)
            variant['shots'][0][1] = [x.upper() for x in variant['shots'][0][1]]
            broken = json.dumps(variant)
        try:
            parse(broken)
        except ValueError:
            if compile_scene(parse(broken,repair=True)) != row['code']:
                raise ValueError('repair changed scene')
        else:
            raise ValueError('negative was valid')
        pairs.append(dict(id=uid,prompt=example['messages'][:1],chosen=example['messages'][1:],
                          rejected=[dict(role='assistant',content=broken)]))
    if len(train)<72 or len(validation)<15 or min(counts[f] for f in {r['family'] for r in candidates()})<3:
        raise ValueError(f'insufficient coverage: {counts}')
    random.Random(42).shuffle(train)
    dest = Path('build/director-publish')
    (dest/'training').mkdir(parents=True,exist_ok=False)
    write_jsonl(dest/'train.jsonl',train)
    write_jsonl(dest/'validation.jsonl',validation)
    write_jsonl(dest/'format-pairs.jsonl',pairs)
    for name in ('renders.jsonl','votes.jsonl'):
        shutil.copyfile(out/name,dest/name)
    for name in ('benchmark.jsonl','training/train_visualgemma.py','training/bootstrap_halo.sh','director.py'):
        shutil.copyfile(name,dest/name)
    config = yaml.safe_load(Path('training/sft.yaml').read_bytes())
    interval = (len(train)+3)//4
    config.update(learning_rate=.0001,max_steps=2*interval,warmup_steps=max(2,interval//10),
                  save_steps=interval,save_total_limit=2,eval_strategy='steps',eval_steps=interval,
                  prediction_loss_only=True,per_device_eval_batch_size=1,load_best_model_at_end=True,
                  metric_for_best_model='eval_loss',greater_is_better=False)
    (dest/'training/sft.yaml').write_text(yaml.safe_dump(config))
    tokenizer = AutoTokenizer.from_pretrained(MODEL,revision=MODEL_REVISION,token=False)
    manifest = dict(version='v3-director',accepted_rows=len(train),validation_rows=len(validation),
                    benchmark_rows=12,training_families=sorted(set(counts)-HELD),counts=counts,
                    train_sha256=sha(dest/'train.jsonl'),validation_sha256=sha(dest/'validation.jsonl'),
                    train=profile(tokenizer,train,config),validation=profile(tokenizer,validation,config))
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
# VisualGemma director experiment
Original JSON visual plans with rendered frame and written narration screening by two models.
Format pairs are synthetic interface faults for diagnostics, excluded from SFT.
''')
    print(json.dumps(manifest))


if __name__ == '__main__':
    import sys
    {'render':render,'review':review,'export':export}[sys.argv[1]](Path('build/director'))
