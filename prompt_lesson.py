"""V5 prompt-to-video prototype for whole-dollar backpack discount lessons."""
import argparse
import json
from pathlib import Path
import re
import shutil

from sale_script import scenes
from v5_protocol import PREFIX

REVISION='85833a4bbf11bad0a4c29449357d6ce1119acb86'


def infer(prompt):
    import torch
    from peft import PeftModel
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from constrained import processor
    from v5_protocol import trace_ops, visual_ops, v5_skills
    base='google/gemma-4-E4B-it'
    revision='4ecc2ba63bcac23ba4a767fc87025b1450f84c9c'
    tok=AutoTokenizer.from_pretrained(base,revision=revision)
    model=AutoModelForCausalLM.from_pretrained(base,revision=revision,dtype=torch.bfloat16,
                                              attn_implementation='eager').to('cuda')
    model=PeftModel.from_pretrained(model,'sundaram2021/visualgemma-gemma4-e4b-v5-sft',revision=REVISION).eval()
    text=tok.apply_chat_template([dict(role='user',content=PREFIX+prompt)],tokenize=False,add_generation_prompt=True)
    x=tok(text,return_tensors='pt',add_special_tokens=False).to('cuda')
    n=x.input_ids.shape[1]
    ops=sorted(trace_ops.OPS|visual_ops.OPS|v5_skills.OPS)
    with torch.inference_mode():
        seq=model.generate(**x,do_sample=False,max_new_tokens=192,logits_processor=[processor(tok,n,ops)])
    return dict(prompt=prompt,revision=REVISION,arm='v5',final=tok.decode(seq[0,n:],skip_special_tokens=True))


def expand(attempt):
    prompt=attempt['prompt']
    program=json.loads(attempt['final'])
    prices=re.findall(r'\$(\d+)\b(?!\.\d)',prompt)
    rates=re.findall(r'(?<![\d.])(\d+)\s*%',prompt)
    if (attempt['revision']!=REVISION or attempt['arm']!='v5' or 'backpack' not in prompt.lower()
            or len(prices)!=1 or len(rates)!=1 or [int(prices[0]),int(rates[0])]!=program.get('args')):
        raise ValueError('Expected a single backpack price and percentage matching the V5 extraction')
    return scenes(program)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--attempt',type=Path)
    source.add_argument('--prompt')
    parser.add_argument('--slug',default='backpack-discount')
    parser.add_argument('--package',action='store_true')
    args=parser.parse_args()
    attempt=json.loads(args.attempt.read_bytes()) if args.attempt else infer(args.prompt)
    from lesson_media import produce
    from sale_visual import frame
    metrics=produce(expand(attempt),frame,args.slug)
    print(json.dumps(metrics,indent=2))
    if args.package:
        dest=Path('demos')
        dest.mkdir(exist_ok=True)
        for suffix in ('.mp4','-preview.jpg','-timeline.json'):
            shutil.copyfile(Path('build')/(args.slug+suffix),dest/(args.slug+suffix))
        srt=(Path('build')/(args.slug+'.srt')).read_text(encoding='utf8')
        (dest/(args.slug+'.srt')).write_text(srt.rstrip()+'\n',encoding='utf8')
        (dest/(args.slug+'.json')).write_text(json.dumps(attempt,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
