# VisualGemma curriculum v0

The first expanded data release is frozen at [Hugging Face revision 7d5d0f9](https://huggingface.co/datasets/sundaram2021/visualgemma-sft-v0/tree/7d5d0f98545a11743a39d7f475d501e1fe4dbbc3).
The [GitHub Actions audit](https://github.com/sundaram2021/VisualGemma/actions/runs/48845677487) rendered all 68 candidates and obtained 68 Nebius judgments. The SFT split includes the 37 examples that passed correctness, layout, pedagogy, and narration alignment.
The remaining 31 examples were held back. Some judge explanations contradicted the deterministic trace or its own description. This is an eligibility decision, not an estimate of the dataset's underlying error rate.

| Training family | Accepted rows |
| --- | ---: |
| arithmetic mean | 8 |
| empirical probability | 9 |
| insertion sort | 2 |
| matrix transform | 8 |
| queue fifo | 2 |
| stack lifo | 1 |
| vector addition | 7 |

The benchmark contains 12 prompts from four families absent from training. The dataset and adapter repositories are private.
The judge inspected four sampled frames per clip, the source code and the written narration. The pilot did not include synthesized voiceovers or perceptual checking of every frame.

The [Halo training job](https://huggingface.co/jobs/sundaram2021/6b1c3ffe83f78225c49d9324) uses Gemma 4 E4B and a 20-step LoRA SFT recipe on one H200. The original [container job](https://huggingface.co/jobs/sundaram2021/6b1c3f3dcc12545d6561ee72) encountered an ECR rate limit. The training job bootstraps the pinned Halo source on NVIDIA's PyTorch base container.

Halo completed all 20 optimizer steps (two epochs). Its reported aggregate training loss was 1.181. The [private adapter](https://huggingface.co/sundaram2021/visualgemma-gemma4-e4b-lora/tree/00eb22339156716c826c12bf527857cf96e87021) contains the PEFT config and weights. No held-out model performance was measured in this run.
