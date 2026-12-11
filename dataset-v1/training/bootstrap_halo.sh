#!/usr/bin/env bash
# Run inside NVIDIA PyTorch 26.03 with a pinned dataset revision and HF_TOKEN.
set -eu
git init /tmp/halo
git -C /tmp/halo fetch --depth=1 https://github.com/whitecircle/halo.git cc8e28e52c442bf8514711b88850f6f3abbeb81a
git -C /tmp/halo checkout --detach FETCH_HEAD
cd /tmp/halo
python -m pip install --disable-pip-version-check uv==0.10.12
python -m pip uninstall -y numba notebook grpcio torchvision scikit-learn matplotlib pytest transformer_engine || true
python -m pip install --ignore-installed --no-deps PyYAML pygments wheel
uv pip install --system --break-system-packages --no-deps --index https://download.pytorch.org/whl/cu130 torch==2.11.0+cu130
uv export --frozen --no-dev --no-emit-project --no-emit-package causal-conv1d --no-emit-package torch --no-hashes --format requirements-txt -o /tmp/halo-requirements.txt >/dev/null
uv pip install --system --break-system-packages --no-deps -r /tmp/halo-requirements.txt
uv pip install --system --break-system-packages --no-deps -e .
python -c "import torch, transformers; print('HALO_RUNTIME', torch.__version__, transformers.__version__, torch.cuda.get_device_name())"
python -c "import os,runpy; from huggingface_hub import hf_hub_download; p=hf_hub_download(os.environ.get('VG_DATASET','sundaram2021/visualgemma-sft-v0'),'training/train_visualgemma.py',repo_type='dataset',revision=os.environ['VG_DATA_REVISION'],token=os.environ['HF_TOKEN']); runpy.run_path(p,run_name='__main__')"
