#!/usr/bin/env bash
# Run inside NVIDIA PyTorch with pinned dataset revision and HF_TOKEN.
# Downloads the eval script + frozen benchmark from the dataset repo,
# installs peft, generates base+adapter completions, uploads generations.
set -eu
python -m pip install --quiet peft
python - <<'PY'
import os
from huggingface_hub import hf_hub_download
dataset = os.environ.get("VG_DATASET", "sundaram2021/visualgemma-sft-v1")
revision = os.environ["VG_DATA_REVISION"]
token = os.environ["HF_TOKEN"]
script = hf_hub_download(dataset, "training/eval_on_hf.py", repo_type="dataset",
                         revision=revision, token=token)
benchmark = hf_hub_download(dataset, "benchmark.jsonl", repo_type="dataset",
                            revision=revision, token=token)
env = dict(os.environ, VG_BENCHMARK=benchmark)
import runpy
runpy.run_path(script, run_name="__main__")
PY
