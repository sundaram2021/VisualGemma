"""Shared request protocol. The GPU worker receives only the instructions and questions."""
import json
from pathlib import Path
from pipeline import read_jsonl, digest
import grounded
import trace_ops
import visual_ops
import v5_skills

PREFIX = grounded.PROMPT.removesuffix('Lesson: ') + v5_skills.INSTRUCTION
DEMO = 'Teach me how to calculate the sale price of an $80 backpack with 25% off. Explain the savings first.'


def solve(op,args):
    if op in v5_skills.OPS:
        trace, plan = v5_skills.solve(op,args)
        return dict(op=op,args=args,trace=trace),plan
    return grounded.solve(op,args)


def cases():
    items=grounded.fresh()+read_jsonl(Path('v5_holdout.jsonl'))
    for case in items:
        expected,_=solve(case['op'],case['args'])
        if 'answer' in case and expected['trace'][-1]!=case['answer']:
            raise ValueError(case['id'])
    return items


def score(raw,case):
    try:
        obj=json.loads(raw)
        if (not isinstance(obj,dict) or set(obj)!={'op','args','trace'} or not isinstance(obj['op'],str)
                or not isinstance(obj['trace'],list) or not all(type(v) is str for v in obj['trace'])):
            return 'invalid'
        correct,_=solve(obj['op'],obj['args'])
    except (ValueError,TypeError,KeyError,ArithmeticError,RecursionError,IndexError):
        return 'invalid'
    if obj['op']!=case['op'] or digest(obj['args'])!=digest(case['args']):
        return 'wrong_operands'
    return 'exact' if correct['trace']==obj['trace'] else 'wrong_trace'
