"""Verify the pinned data and tokenizer, run Halo SFT, and save the adapter."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download, snapshot_download
from transformers import AutoTokenizer
import yaml


MODEL = "google/gemma-4-E4B-it"
MODEL_REVISION = "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c"
DATASET = os.environ.get("VG_DATASET", "sundaram2021/visualgemma-sft-v0")
ADAPTER = os.environ.get("VG_ADAPTER", "sundaram2021/visualgemma-gemma4-e4b-lora")


def main():
    revision = os.environ["VG_DATA_REVISION"]
    token = os.environ["HF_TOKEN"]

    def get_file(name):
        return Path(hf_hub_download(DATASET, name, repo_type="dataset", revision=revision, token=token))

    manifest = json.loads(get_file("manifest.json").read_text())
    train_path = get_file("train.jsonl")
    # Normalize CRLF->LF: manifests are pinned over LF bytes (git/HF storage),
    # while files authored on Windows may carry CRLF.
    train_bytes = train_path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(train_bytes).hexdigest() != manifest["train_sha256"]:
        raise ValueError("training file does not match the frozen manifest")
    rows = [json.loads(line) for line in train_bytes.splitlines() if line.strip()]
    if len(rows) < 24 or len(rows) != manifest["accepted_rows"] or len(manifest["training_families"]) < 6:
        raise ValueError("dataset is below the pilot training threshold")
    train_prompts = {row["messages"][0]["content"].strip().casefold() for row in rows}
    holdout = [json.loads(line) for line in get_file("benchmark.jsonl").read_text().splitlines() if line.strip()]
    if len(holdout) != manifest["benchmark_rows"] or train_prompts.intersection(
        row["prompt"].strip().casefold() for row in holdout
    ):
        raise ValueError("held-out prompts overlap training or do not match the manifest")
    config = yaml.safe_load(get_file("training/sft.yaml").read_text())
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REVISION, token=False)
    lengths = []
    for row in rows:
        messages = row["messages"]
        if [message["role"] for message in messages] != ["user", "assistant"]:
            raise ValueError("a training conversation has the wrong roles")
        template = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=False)
        if config["assistant_message_template"] not in template:
            raise ValueError("Gemma assistant marker is missing")
        input_ids = tokenizer.encode(template, add_special_tokens=False)
        if len(input_ids) > config["max_length"]:
            raise ValueError("an SFT example would be truncated")
        lengths.append(len(input_ids))
    print(f"HALO_DATA_PREFLIGHT accepted={len(rows)} holdout={len(holdout)} max_tokens={max(lengths)}", flush=True)

    model_path = snapshot_download(MODEL, revision=MODEL_REVISION, token=False,
                                   allow_patterns=["*.safetensors", "*.json", "*.jinja", "*.model"])
    output = Path(config["output_dir"])
    dataset_path = train_path
    if manifest.get('version') in ('v2-reviewed','v3-director','v4-grounded','v5-grounded','v6-grounded','v7-grounded','v8-grounded'):
        from datasets import DatasetDict, load_dataset
        validation = get_file('validation.jsonl')
        if hashlib.sha256(validation.read_bytes()).hexdigest() != manifest['validation_sha256']:
            raise ValueError('validation checksum mismatch')
        splits = load_dataset('json', data_files={'train':str(train_path), 'test':str(validation)})
        split_key = 'lesson_id' if manifest['version'].endswith('-grounded') else 'family'
        if (len(splits['test']) != manifest['validation_rows'] or
                set(splits['train'][split_key]) & set(splits['test'][split_key])):
            raise ValueError('unexpected validation split')
        dataset_path = Path('/tmp/visualgemma-v2-splits')
        DatasetDict({k: v.select_columns(['messages']) for k,v in splits.items()}).save_to_disk(str(dataset_path))
    config.update(model_name_or_path=model_path, dataset=[str(dataset_path)])
    runtime = Path("/tmp/visualgemma-sft-runtime.yaml")
    runtime.write_text(yaml.safe_dump(config))
    command = ["halo", "launch", "sft", str(runtime)]
    subprocess.run(command, check=True)

    if config.get('load_best_model_at_end'):
        states = list(output.glob('checkpoint-*/trainer_state.json'))
        state = json.loads(max(states, key=lambda p:int(p.parent.name.split('-')[-1])).read_bytes())
        if not state.get('best_model_checkpoint') or state['global_step'] != config['max_steps']:
            raise RuntimeError('no validation-selected checkpoint or incomplete run')
        output = Path(state['best_model_checkpoint'])
        print('HALO_SELECTED', output.name, 'eval_loss', state['best_metric'], flush=True)
    adapter_config = output / "adapter_config.json"
    weights = output / "adapter_model.safetensors"
    if not adapter_config.is_file() or not weights.is_file():
        saved = sorted(output.glob("checkpoint-*/adapter_model.safetensors"),
                       key=lambda file: int(file.parent.name.split("-")[-1]))
        if not saved:
            raise RuntimeError("Halo did not write an adapter")
        weights = saved[-1]
        adapter_config = weights.with_name("adapter_config.json")
    data = json.loads(adapter_config.read_text())
    data["base_model_name_or_path"] = MODEL
    data["revision"] = MODEL_REVISION
    adapter_config.write_text(json.dumps(data, indent=2) + "\n")
    card = f'''---
base_model: {MODEL}
datasets:
- {DATASET}
library_name: peft
pipeline_tag: text-generation
---
# VisualGemma Gemma 4 E4B pilot adapter

This private LoRA adapter is a supervised fine-tuning pilot for short, narrated Manim lessons.
It used {len(rows)} reviewed examples from dataset revision `{revision}` on Halo.
The {len(holdout)} benchmark prompts did not enter training. This run does not measure benchmark accuracy.
'''
    operations = [
        CommitOperationAdd(path_in_repo=weights.name, path_or_fileobj=weights),
        CommitOperationAdd(path_in_repo=adapter_config.name, path_or_fileobj=adapter_config),
        CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=card.encode()),
    ]
    api = HfApi(token=token)
    api.create_repo(ADAPTER, repo_type="model", private=True, exist_ok=True)
    api.create_commit(repo_id=ADAPTER, operations=operations,
                                    commit_message="Save the pinned VisualGemma Halo adapter")
    print(f"HALO_ADAPTER_SAVED https://huggingface.co/{ADAPTER}", flush=True)


if __name__ == "__main__":
    main()
