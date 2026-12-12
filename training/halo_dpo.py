# V4 preference stage
"""Run after train_visualgemma.py in the same pinned Halo runtime."""
import gc
import json
import os
from pathlib import Path
import subprocess

import torch
import yaml
from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
from peft import PeftModel
from transformers import AutoTokenizer, AutoModelForCausalLM


MODEL = 'google/gemma-4-E4B-it'
REVISION = '4ecc2ba63bcac23ba4a767fc87025b1450f84c9c'
SFT = Path('/tmp/visualgemma-adapter')
MERGED = Path('/tmp/v4-merged')
OUTPUT = Path('/tmp/v4-dpo')
FILES = ('adapter_config.json', 'adapter_model.safetensors')
MAX_LENGTH = 2048


def adapter(root):
    root = Path(root)
    checkpoints = sorted((p for p in root.glob('checkpoint-*') if p.name[11:].isdigit()),
                         key=lambda p: int(p.name[11:]), reverse=True)
    states = [json.loads(p.read_bytes()) for d in [root, *checkpoints]
              if (p := d / 'trainer_state.json').is_file()]
    best = max(states, key=lambda s: s.get('global_step', 0), default={}).get('best_model_checkpoint')
    candidates = [root / Path(best).name] if best and checkpoints else [root, *checkpoints]
    for d in candidates:
        if all((d / f).is_file() for f in FILES):
            return d
    raise FileNotFoundError(f'No complete adapter at {best or root}')


def merge_sft(root=SFT, destination=MERGED):
    """Rebuild the DPO base for inference from the identical local SFT adapter."""
    selected = adapter(root)
    print('Merging SFT:', selected, flush=True)
    base = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=REVISION, dtype=torch.bfloat16, attn_implementation='sdpa')
    merged = PeftModel.from_pretrained(base, str(selected)).merge_and_unload(safe_merge=True)
    merged.save_pretrained(destination)
    AutoTokenizer.from_pretrained(MODEL, revision=REVISION, token=False).save_pretrained(destination)
    return destination


def check_pairs(path):
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION, token=False)
    count = 0
    with open(path, encoding='utf-8') as stream:
        for i, line in enumerate(stream, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            for key in ('prompt', 'chosen', 'rejected'):
                messages = row[key]
                if not isinstance(messages, list) or not messages or any(
                    not isinstance(m['content'], str) or not m['content'].strip() for m in messages
                ):
                    raise ValueError(f'Invalid {key} on line {i}')
            if row['chosen'] == row['rejected']:
                raise ValueError(f'Identical replies on line {i}')
            for key in ('chosen', 'rejected'):
                if row[key][0]['role'] != 'assistant':
                    raise ValueError(f'Expected assistant continuation on line {i}')
                text = tokenizer.apply_chat_template(row['prompt'] + row[key], tokenize=False,
                                                     add_generation_prompt=False)
                if len(tokenizer.encode(text, add_special_tokens=False)) > MAX_LENGTH:
                    raise ValueError(f'{key} would be truncated on line {i}')
            count += 1
    if not count:
        raise ValueError('Empty preference.jsonl')
    print('DPO pairs:', count, flush=True)


def main():
    repo = os.environ['VG_ADAPTER'] + '-dpo'
    token = os.environ['HF_TOKEN']
    if OUTPUT.exists() and any(OUTPUT.iterdir()):
        raise FileExistsError(f'Refusing to reuse previous run: {OUTPUT}')
    pairs = hf_hub_download(os.environ['VG_DATASET'], 'preference.jsonl', repo_type='dataset',
                            revision=os.environ['VG_DATA_REVISION'], token=token)
    check_pairs(pairs)
    merge_sft()
    gc.collect()

    # PEFT disables the new adapter for reference scores on the merged SFT policy.
    config = dict(
        model_name_or_path=str(MERGED), dataset=[pairs], output_dir=str(OUTPUT),
        attn_implementation='sdpa', use_liger_kernel=False, bf16=True, pad_token='<pad>',
        use_peft=True, lora_r=16, lora_alpha=32, lora_target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj'],
        beta=0.1, loss_type='sigmoid', max_length=MAX_LENGTH, learning_rate=5e-6,
        num_train_epochs=1, per_device_train_batch_size=1, gradient_accumulation_steps=4,
        gradient_checkpointing=True, gradient_checkpointing_kwargs={'use_reentrant': False},
        eval_strategy='no', save_strategy='epoch', save_only_model=True, save_total_limit=1,
        logging_steps=1, report_to='none', dataloader_num_workers=0,
    )
    runtime = Path('/tmp/v4-dpo.yaml')
    runtime.write_text(yaml.safe_dump(config))
    subprocess.run(['halo', 'launch', 'preference/dpo', str(runtime)], check=True)

    saved = adapter(OUTPUT)
    api = HfApi(token=token)
    api.create_repo(repo, private=True, exist_ok=False)
    if not api.model_info(repo).private:
        raise RuntimeError('Refusing to upload to a public repo')
    result = api.create_commit(repo_id=repo, commit_message='Save DPO LoRA for SFT-merged Gemma 4 E4B',
                       operations=[CommitOperationAdd(path_in_repo=f, path_or_fileobj=saved / f) for f in FILES])
    print('DPO_SAVED',result.oid,flush=True)


if __name__ == '__main__':
    main()
