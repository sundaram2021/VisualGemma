"""HF GPU inference: paired greedy generation and format-only retries."""
import json
import os
from pathlib import Path
import torch
from huggingface_hub import HfApi,snapshot_download
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer, LogitsProcessorList
from constrained import processor, _grammar

cfg=json.loads(Path('inputs.json').read_bytes())
model_id='google/gemma-4-E4B-it'
rev='4ecc2ba63bcac23ba4a767fc87025b1450f84c9c'
tok=AutoTokenizer.from_pretrained(model_id,revision=rev)
base=AutoModelForCausalLM.from_pretrained(model_id,revision=rev,dtype=torch.bfloat16,attn_implementation='eager').to('cuda')
grammar=_grammar(cfg['ops'])
model=None
rows=[]
for arm,(repo,revision) in cfg['arms'].items():
    adapter=snapshot_download(repo,revision=revision)
    if model is None:
        model=PeftModel.from_pretrained(base,adapter,adapter_name=arm)
    else:
        model.load_adapter(adapter,adapter_name=arm)
    model.set_adapter(arm)
    model.eval()
    for uid,prompt in cfg['prompts']:
        chat=tok.apply_chat_template([dict(role='user',content=cfg['prefix']+prompt)],tokenize=False,add_generation_prompt=True)
        x=tok(chat,add_special_tokens=False,return_tensors='pt').to('cuda')
        length=x.input_ids.shape[1]
        def generate(rules):
            with torch.inference_mode():
                out=model.generate(**x,do_sample=False,max_new_tokens=192,pad_token_id=tok.eos_token_id,
                    logits_processor=LogitsProcessorList(rules))
            return tok.decode(out[0,length:],skip_special_tokens=True,clean_up_tokenization_spaces=False)
        raw=generate([])
        final=raw
        retry=not grammar.fullmatch(raw)
        if retry:
            try:
                final=generate([processor(tok,length,cfg['ops'])])
            except ValueError:
                final=''
        rows.append(dict(id=uid,arm=arm,revision=revision,prompt=prompt,raw=raw,final=final,retry=retry))
    print(arm,len(rows),flush=True)
api=HfApi(token=os.environ['HF_TOKEN'])
repo=os.environ['VG_OUTPUT']
api.create_repo(repo,repo_type='dataset',private=True,exist_ok=False)
api.upload_file(repo_id=repo,repo_type='dataset',path_in_repo='attempts.jsonl',
                path_or_fileobj=''.join(json.dumps(r)+'\n' for r in rows).encode())
