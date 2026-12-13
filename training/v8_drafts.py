"""Embedded in the HF job by train_v8.mine (mirrors training/v5_drafts.py).

Questions in DRAFT_PAYLOAD are already PREFIX7-prefixed by train_v8.mine.
Loads the V7 adapter merged on Gemma (bf16, eager), greedy raw generation
only (no constrained logits processor), and uploads drafts.jsonl to the
MINING dataset named by VG_OUTPUT.
"""
import hashlib
import json
import os
from pathlib import Path

import torch
from huggingface_hub import HfApi, snapshot_download
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

env = os.environ
tokenizer = AutoTokenizer.from_pretrained(env['VG_MODEL'], revision=env['VG_BASE'])
base = AutoModelForCausalLM.from_pretrained(env['VG_MODEL'], revision=env['VG_BASE'],
    dtype=torch.bfloat16, attn_implementation='eager').to('cuda')
model = PeftModel.from_pretrained(base, snapshot_download(env['VG_SFT'], revision=env['VG_REV'])).merge_and_unload(safe_merge=True).eval()
rows = []
_prompts = json.loads(Path(env.get('VG_PROMPTS', 'prompts.json')).read_bytes())
for uid, question in _prompts:
    chat = tokenizer.apply_chat_template([dict(role='user', content=question)], tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(chat, return_tensors='pt', add_special_tokens=False).to('cuda')
    with torch.inference_mode():
        out = model.generate(**inputs, do_sample=False, max_new_tokens=192, pad_token_id=tokenizer.eos_token_id)
    raw = tokenizer.decode(out[0, inputs.input_ids.shape[1]:], skip_special_tokens=True)
    rows.append(dict(id=uid, raw=raw, sft=env['VG_REV'],
                     prompt_sha256=hashlib.sha256(question.encode()).hexdigest()))
api = HfApi(token=env['HF_TOKEN'])
api.create_repo(env['VG_OUTPUT'], repo_type='dataset', private=True, exist_ok=True)
api.upload_file(repo_id=env['VG_OUTPUT'], repo_type='dataset', path_in_repo='drafts.jsonl',
                path_or_fileobj=''.join(json.dumps(r) + '\n' for r in rows).encode())
