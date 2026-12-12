"""Pinned V4 GPU stage, then a separate CPU-only scoring job. No reference answers in generation inputs."""
import base64
import json
import os
from pathlib import Path
import re
import sys
import time
from huggingface_hub import HfApi, hf_hub_download

DATA='sundaram2021/visualgemma-grounded-v4'
REV='23b18f207e81cdf9e53f04b717f7cf22a52cd8d8'
SFT='sundaram2021/visualgemma-gemma4-e4b-v4-sft'
SFT_REV='15ce421228fd5205a4874f584e1203bbaee2823c'
RESULTS='sundaram2021/visualgemma-v4-attempts'


def launch(stage):
    api=HfApi(token=os.environ['HF_TOKEN'])
    from launch_hf_job import check_training_data,follow
    check_training_data(api,DATA,REV)
    from hashlib import sha256
    p=hf_hub_download(DATA,'preference.jsonl',repo_type='dataset',revision=REV,token=os.environ['HF_TOKEN'])
    if sha256(Path(p).read_bytes()).hexdigest() != '371989aeb4a2ab9b9e12c19e6c53f0d2c3c982ce3115eea1bbe7c6ef22f12898':
        raise ValueError('preference checksum mismatch')
    env=dict(VG_ADAPTER=SFT,VG_DATASET=DATA,VG_DATA_REVISION=REV)
    if stage=='preference' and api.repo_exists(SFT+'-dpo'):
        raise ValueError('DPO repo exists')
    if stage=='generate':
        info=api.model_info(SFT+'-dpo')
        env['DPO_SHA']=info.sha
        if not info.private or api.repo_exists(RESULTS,repo_type='dataset'):
            raise ValueError('unexpected input or occupied output')
    setup=Path('training/bootstrap_halo.sh').read_text().split('python -c "import os,runpy;')[0]
    setup+='\nmkdir -p /tmp/vg4\ncd /tmp/vg4\n'
    for file in ('training/v4_job.py','training/halo_dpo.py','grounded.py','trace_ops.py','visual_ops.py',
                 'director.py','pipeline.py','fresh.jsonl','benchmark.jsonl'):
        path=Path(file)
        data=base64.b64encode(path.read_bytes()).decode()
        setup+=f'echo {data} | base64 -d > {path.name}\n'
    setup+=f'python v4_job.py worker-{stage}\n'
    job=api.run_job(image='nvcr.io/nvidia/pytorch:26.03-py3',flavor='h200',timeout=3600,
        command=['bash','-c',setup],env=env,secrets={'HF_TOKEN':os.environ['HF_TOKEN']})
    print('HF_JOB',job.id,flush=True)
    try:
        follow(api,job.id,125,30)
    finally:
        for jid in (['6b1d5f0fcc12545d6565b73b',job.id] if stage=='preference' else [job.id]):
            for line in api.fetch_job_logs(job_id=jid):
                if re.search(r'Traceback|Error:|HALO_SELECTED|DPO_SAVED|train_loss|eval_loss|rewards/accuracies|VG4_',line):
                    print(re.sub(r'hf_[A-Za-z0-9]{15,}|https?://\S+', '[redacted]',line)[-480:])
    info=api.model_info(SFT+'-dpo') if stage=='preference' else api.dataset_info(RESULTS)
    if not info.private or not info.sha:
        raise ValueError('missing private checkpoint')
    print('OUTPUT_VERIFIED',info.sha)


def worker(stage):
    from huggingface_hub import snapshot_download
    import halo_dpo as dpo
    sft=snapshot_download(SFT, revision=SFT_REV, allow_patterns=list(dpo.FILES),local_dir=str(dpo.SFT))
    if stage=='preference':
        dpo.main()
        return
    from grounded import PROMPT,fresh
    from pipeline import read_jsonl,write_jsonl
    import torch
    from peft import PeftModel
    tok=dpo.AutoTokenizer.from_pretrained(dpo.MODEL,revision=dpo.REVISION)
    prompts=[(r['id'], r['prompt']) for r in fresh()+read_jsonl(Path('benchmark.jsonl'))]
    model=dpo.AutoModelForCausalLM.from_pretrained(dpo.MODEL,revision=dpo.REVISION,dtype=torch.bfloat16,
                                               attn_implementation='eager').to('cuda')
    rows=[]
    for name in ('base','sft','dpo'):
        if name=='sft':
            model=PeftModel.from_pretrained(model,sft).merge_and_unload(safe_merge=True)
        if name=='dpo':
            model=PeftModel.from_pretrained(model,snapshot_download(SFT+'-dpo',revision=os.environ['DPO_SHA']))
        model.eval()
        for key,prompt in prompts:
            conversation=[{'role':'user','content':PROMPT+prompt}]
            text=tok.apply_chat_template(conversation,tokenize=False,add_generation_prompt=True)
            inputs=tok(text,add_special_tokens=False,return_tensors='pt').to('cuda')
            start=time.monotonic()
            with torch.inference_mode():
                seq=model.generate(**inputs,do_sample=False,max_new_tokens=384,pad_token_id=tok.eos_token_id)
            raw=tok.decode(seq[0][inputs['input_ids'].shape[1]:],skip_special_tokens=True)
            rows.append(dict(id=key,arm=name,raw=raw,seconds=round(time.monotonic()-start,3)))
        print('VG4_GENERATED',name,len(rows),flush=True)
    write_jsonl(Path('attempts.jsonl'),rows)
    api=HfApi(token=os.environ['HF_TOKEN'])
    api.create_repo(RESULTS,repo_type='dataset',private=True,exist_ok=False)
    api.upload_file(repo_id=RESULTS,repo_type='dataset',path_in_repo='attempts.jsonl',
                    path_or_fileobj='attempts.jsonl',commit_message='Paired V4 attempts at DPO '+os.environ['DPO_SHA'])


if __name__=='__main__':
    stage=sys.argv[1]
    if stage in ('worker-preference','worker-generate'):
        worker(stage[7:])
    elif stage in ('preference','generate'):
        launch(stage)
    else:
        raise SystemExit('unknown stage')
