"""Local planning: deterministic examples, editable calls or opt-in V6 CUDA inference."""
import json
import os
from pathlib import Path
import re
from functools import lru_cache
from threading import Lock

from studio_script import expand
from v5_protocol import PREFIX, solve

REV='f78d585a694c6da8af544648f67971b0a53db14c'
PROBABILITY='Explain why the probability of blue changes when drawing without replacement. A bag has 4 red and 4 blue counters. The first draw was red. What is the chance of blue on the second draw?'
EXAMPLES={
    PROBABILITY:('Two draws',None),
    'What is the fastest path from A to C? Two-way times: A-B 2, B-C 4, A-C 9.':('Routes',('route',['A','C',[['A','B',2],['B','C',4],['A','C',9]]])),
    'Add 1/3 and 1/4.':('Fractions',('fracadd',[1,3,1,4])),
    'Convert binary 1101 to decimal.':('Binary',('bits',['1101'])),
    'Compare y=x+1 and y=2x on (0,1), (1,2), (2,3).':('Line fitting',('fit',[[[0,1],[1,2],[2,3]],[[1,1],[2,0]]])),
}
GPU=Lock()


@lru_cache(maxsize=1)
def load_model():
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    import torch
    name='google/gemma-4-E4B-it'
    base_rev='4ecc2ba63bcac23ba4a767fc87025b1450f84c9c'
    tokenizer=AutoTokenizer.from_pretrained(name,revision=base_rev)
    base=AutoModelForCausalLM.from_pretrained(name,revision=base_rev,dtype=torch.bfloat16,attn_implementation='eager').to('cuda')
    return tokenizer,PeftModel.from_pretrained(base,'sundaram2021/visualgemma-gemma4-e4b-v6-sft',revision=REV).eval()


def infer(prompt):
    import torch
    from constrained import processor
    from v5_protocol import v5_skills,trace_ops,visual_ops
    with GPU, torch.inference_mode():
        tok,model=load_model()
        chat=tok.apply_chat_template([dict(role='user',content=PREFIX+prompt)],tokenize=False,add_generation_prompt=True)
        x=tok(chat,add_special_tokens=False,return_tensors='pt').to('cuda')
        n=x.input_ids.shape[1]
        ops=sorted(v5_skills.OPS|trace_ops.OPS|visual_ops.OPS)
        ids=model.generate(**x,max_new_tokens=192,do_sample=False,logits_processor=[processor(tok,n,ops)])
        return json.loads(tok.decode(ids[0,n:],skip_special_tokens=True))


def draw_args(prompt):
    text=prompt.lower()
    colors=r'(red|blue|yellow|green|purple|white|orange)'
    counts=re.findall(r'\b([1-5])\s+'+colors+r'\b',text)
    rules=re.findall(r'\b(without|with) replacement\b',text)
    first=re.findall(r'\bfirst (?:draw )?(?:was |is )?'+colors+r'\b',text)
    second=re.findall(r'\b'+colors+r' on the second draw\b',text)
    if len(counts)!=2 or not len(rules)==len(first)==len(second)==1:
        raise ValueError('Use the Two draws example format. Specify 1–5 counters of each color, with or without replacement.')
    (n,a),(m,b)=counts
    return [a,int(n),b,int(m),first[0],second[0],rules[0]=='with']


def plan(prompt):
    prompt=prompt.strip()
    source='Local rule'
    if prompt.startswith('{'):
        draft=json.loads(prompt)
        source='Explicit program'
    elif os.environ.get('VG_LOCAL_V6')=='1':
        draft=infer(prompt)
        source='V6 local inference'
    elif prompt==PROBABILITY:
        attempt=json.loads(Path('demos/two-draws.json').read_bytes())
        if attempt['revision']!=REV or attempt['prompt']!=prompt:
            raise ValueError('Recorded attempt does not match this request')
        draft=json.loads(attempt['final'])
        source='V6 recorded output'
    elif prompt in EXAMPLES:
        op,args=EXAMPLES[prompt][1]
        draft=dict(op=op,args=args)
    elif 'replacement' in prompt.lower():
        draft=dict(op='draw',args=draw_args(prompt))
    elif match:=re.fullmatch(r'add (\d+)/(\d+) and (\d+)/(\d+)\.?',prompt,re.I):
        draft=dict(op='fracadd',args=list(map(int,match.groups())))
    elif match:=re.fullmatch(r'convert binary ([01]+) to decimal\.?',prompt,re.I):
        draft=dict(op='bits',args=[match[1]])
    else:
        raise ValueError('Try an example, change its numbers, or enter a JSON program. Other free text requires local V6 inference.')
    if not isinstance(draft,dict) or not isinstance(draft.get('op'),str) or not isinstance(draft.get('args'),list):
        raise ValueError('Expected a JSON object with op and args.')
    op,args=draft['op'],draft['args']
    if not prompt.startswith('{') and ('replacement' in prompt.lower() or op=='draw'):
        verified=draw_args(prompt)
        if op!='draw' or verified!=args:
            source+=' · corrected draw conditions from prompt'
        op,args='draw',verified
    program,_=solve(op,args)
    if 'trace' in draft and draft['trace']!=program['trace']:
        source+=' · recalculated trace'
    from style_packs import infer as infer_style
    style = {'night-market': 'film', 'classroom-photo': 'film-classroom',
             'documentary': 'film-documentary', 'kids-bright': 'film-kids'}[infer_style(prompt)]
    return dict(scenes=expand(program),source=source,program=program,style=style)
