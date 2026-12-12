"""V4: model predicts operands and steps. A bounded interpreter independently executes them."""
from collections import Counter
from pathlib import Path
import json
import re

import trace_ops
import visual_ops
from director import validate, compile_scene
from pipeline import digest, read_jsonl

PROMPT = '''Translate this lesson into exactly one JSON object {"op":"name","args":[...],"trace":["intermediate","answer"]}. No markdown. Choose the operation, extract inputs in the specified order, solve step by step, write results as strings. Never put units in trace. Operators:
affine [x,m,b] gives mx, mx+b. basket [quantity1,price1,quantity2,price2] gives subtotals then total.
steps [start,delta,n] gives value after each increment. scale [start,n] gives each doubling.
tiles [width,height,cutWidth,cutHeight] gives full area, removed area, difference.
dispatch [[names],n] FIFO: each remaining queue as compact JSON string. walk [[[u,v,weight],...]] gives cumulative costs on a fixed walk.
bits [binaryString] gives accumulator times two, then plus bit for each bit.
route [start,target,[[u,v,weight],...]] undirected shortest path, trace is minimum cost or unreachable.
reverse [[names]] reverse linked list, omit null; trace is reversed names one per entry.
fit [[[x,y],...],[[slope,intercept],...]] gives sum of squared errors for each line.
draw [colorA,countA,colorB,countB,firstColor,desiredColor,replaced] gives reduced fraction for second draw. Use lowercase colors and JSON boolean.
Lesson: '''


def solve(op,args):
    if not isinstance(op,str) or not isinstance(args,list):
        raise ValueError('bad operator')
    if op in trace_ops.OPS:
        trace,plan = trace_ops.solve(op,args)
    else:
        full,plan = visual_ops.solve(op,args)
        if op=='fit':
            trace = [v.split('=')[-1] for v in full if re.match(r'L\d+ SSE=',v)]
        elif op=='reverse':
            trace = list(map(str,args[0][::-1]))
        elif op=='route':
            trace = [full[-1].split('cost=')[-1] if 'cost=' in full[-1] else 'unreachable']
        elif op=='draw':
            trace = [full[-1].split('=')[-1]]
    return dict(op=op,args=args,trace=trace),validate(plan)


def fresh():
    rows = read_jsonl(Path('fresh.jsonl'))
    if digest(rows)!='4ae237b116e6cda2c6edf30f004a2db800f99470b5a5e2c81bbc994988f4d642':
        raise ValueError('holdout changed')
    return rows


def training_rows():
    excluded = {digest([x['op'],x['args']]) for x in fresh()}
    counts = Counter()
    for op,args,prompt in trace_ops.examples():
        if digest([op,args]) in excluded:
            continue
        counts[op]+=1
        gold,plan = solve(op,args)
        yield dict(id=f'{op}-{counts[op]:02}',family=op,prompt=prompt,plan=plan,program=gold,
                   narration=' '.join(s[3] for s in plan['shots']),code=compile_scene(plan),
                   scene='Lesson',target_seconds=15,split='validation' if counts[op]%6==0 else 'train')


def negative(row):
    """One semantic fault, same schema. Retain the original operand list."""
    correct = row['program']
    trace = list(correct['trace'])
    i = int(row['id'].split('-')[-1]) % len(trace)
    if row['family']=='dispatch':
        trace[i] = json.dumps(correct['args'][0][i+2:], separators=(',',':'))
    else:
        trace[i] = str(int(trace[i]) + (1 if i%2 else -1))
    if trace == correct['trace']:
        raise ValueError('invalid negative')
    return dict(correct,trace=trace)


def unpack(text):
    if len(text)>8000:
        raise ValueError('overlong')
    p = json.loads(text)
    if not isinstance(p,dict) or set(p)!={'op','args','trace'} or type(p['trace']) is not list:
        raise ValueError('schema')
    repaired,plan = solve(p['op'],p['args'])
    return repaired,plan,p['trace']==repaired['trace']
