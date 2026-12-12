#!/usr/bin/env bash
# Run inside NVIDIA PyTorch with pinned dataset revision and HF_TOKEN.
# The launcher appends the checked-out generator to this bootstrap.
set -eu
python -m pip install --quiet peft transformers==5.26.0 'jinja2>=3.1.6'
export VG_BENCHMARK=/tmp/benchmark.jsonl
python - <<'PY'
import os
from huggingface_hub import hf_hub_download
dataset = os.environ.get("VG_DATASET", "sundaram2021/visualgemma-sft-v1")
revision = os.environ["VG_DATA_REVISION"]
token = os.environ["HF_TOKEN"]
benchmark = hf_hub_download(dataset, "benchmark.jsonl", repo_type="dataset",
                            revision=revision, token=token)
import hashlib, pathlib
raw = pathlib.Path(benchmark).read_bytes()
if hashlib.sha256(raw).hexdigest() != 'e992717774cf5aa8dda53e00bf548939fc0cad6fac0dae27ee3923b577d6ac27':
    raise ValueError('unexpected benchmark')
pathlib.Path(os.environ['VG_BENCHMARK']).write_bytes(raw)
if dataset.endswith('director-v3'):
    from runpy import run_path
    script = hf_hub_download(dataset, 'director.py', repo_type='dataset', revision=revision, token=token)
    pathlib.Path('/tmp/director-prefix.txt').write_text(run_path(script)['INSTRUCTION'])
PY
