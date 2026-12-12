"""In-job script (Hugging Face Jobs GPU): generate base vs adapter completions.

Mirrors training/train_visualgemma.py pinning: base model revision and
dataset revision come from pinned constants / env, tokenizer chat template
with add_generation_prompt=True, user message ONLY (no checks/facts leak).
Greedy decoding (do_sample=False) for both arms, identical settings.
Output: generations.jsonl locally; uploaded to the eval dataset repo when
VG_UPLOAD=1. Rendering/judging happen later in GitHub Actions (CPU).
"""
import json
import os
import time
from pathlib import Path

MODEL = "google/gemma-4-E4B-it"
MODEL_REVISION = "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c"  # keep in sync with train_visualgemma.py
ADAPTER = os.environ.get("VG_ADAPTER_REPO", "sundaram2021/visualgemma-gemma4-e4b-lora")
EVAL_DATASET = "sundaram2021/visualgemma-eval-v0"
PREFIX = ('Create a 15-second Manim CE scene with a written voiceover. Return JSON with '
          'scene, target_seconds, narration and code. Return only one JSON object, no markdown. '
          'scene is the Python class name, target_seconds is 15, narration is a string, '
          'and code is a self-contained Python string for Manim Community 0.19.0. '
          'Use Text instead of LaTeX and no file access. ')


DIRECTOR = os.environ.get('VG_DATASET','').endswith('director-v3')
if DIRECTOR:
    PREFIX = Path('/tmp/director-prefix.txt').read_text()


def generate_arm(model, tokenizer, benchmark, arm):
    import torch
    rows = []
    for prompt_row in benchmark:
        messages = [{"role": "user", "content": PREFIX + prompt_row["prompt"]}]
        text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(text, add_special_tokens=False, return_tensors="pt").to(model.device)
        started = time.time()
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=2048, do_sample=False,
                                 pad_token_id=tokenizer.eos_token_id)
        completion = tokenizer.decode(
            out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        rows.append({"benchmark_id": prompt_row["id"], "arm": arm,
                     "protocol":"director-v3" if DIRECTOR else "explicit-json-v1", "prefix":PREFIX,
                     "adapter_revision":os.environ['VG_ADAPTER_REVISION'],"model_revision":MODEL_REVISION,
                     "completion": completion,
                     "new_tokens": int(out.shape[1] - inputs["input_ids"].shape[1]),
                     "seconds": round(time.time() - started, 2)})
        print(f"{arm} {prompt_row['id']} done", flush=True)
    return rows


def main():
    import torch
    from huggingface_hub import snapshot_download
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    token = os.environ.get("HF_TOKEN")
    adapter_revision = os.environ.get("VG_ADAPTER_REVISION", "main")
    benchmark_path = Path(os.environ.get("VG_BENCHMARK", "benchmark.jsonl"))
    benchmark = [json.loads(line) for line in benchmark_path.read_text().splitlines() if line.strip()]
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REVISION, token=False)
    model_path = snapshot_download(MODEL, revision=MODEL_REVISION, token=False,
                                   allow_patterns=["*.safetensors", "*.json", "*.jinja", "*.model"])
    base = AutoModelForCausalLM.from_pretrained(
        model_path, torch_dtype=torch.bfloat16, device_map="auto")
    all_rows = generate_arm(base, tokenizer, benchmark, "base")
    # VG_ADAPTER_REPO (or a repo-like VG_ADAPTER value from the launcher) enables the adapter arm.
    adapter_env = os.environ.get("VG_ADAPTER_REPO") or os.environ.get("VG_ADAPTER", "")
    if adapter_env:
        if "/" in adapter_env:
            globals()["ADAPTER"] = adapter_env
        adapter_path = snapshot_download(ADAPTER, revision=adapter_revision, token=token)
        adapted = PeftModel.from_pretrained(base, adapter_path)
        all_rows += generate_arm(adapted, tokenizer, benchmark, "adapter")
    out_path = Path("generations.jsonl")
    out_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in all_rows))
    print(f"EVAL_GENERATIONS_SAVED rows={len(all_rows)}", flush=True)
    if os.environ.get("VG_UPLOAD") == "1":
        from huggingface_hub import CommitOperationAdd, HfApi
        api = HfApi(token=token)
        api.create_repo(EVAL_DATASET, repo_type="dataset", private=True, exist_ok=True)
        api.create_commit(
            repo_id=EVAL_DATASET, repo_type="dataset",
            operations=[CommitOperationAdd(path_in_repo="generations.jsonl", path_or_fileobj=out_path)],
            commit_message="Base vs adapter held-out generations (greedy, first attempt)")


if __name__ == "__main__":
    main()
