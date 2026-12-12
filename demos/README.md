# V5: Backpack discount

[Video](backpack-discount.mp4) · [Preview](backpack-discount-preview.jpg) · [Model response](backpack-discount.json) · [Captions](backpack-discount.srt)

The [V5 experiment](https://github.com/sundaram2021/VisualGemma/actions/runs/49018073529) supplied a verified discount program from an unseen prompt. The model selected the operation, extracted the operands, and calculated savings and price. The six-chapter structure, explanatory prose templates, worked comparisons, and Pillow animations are authored. Kokoro provides narration. This demonstration supports backpack discounts with whole dollar savings, prices $20–200 and discounts 10–90% in steps of five.

After installing the media dependencies and Kokoro assets below, replay the recorded response with `python prompt_lesson.py --attempt demos/backpack-discount.json`. For new prompts use a CUDA environment with PyTorch, PEFT, Transformers 5.26, regex and access to the pinned private V5 adapter:

```sh
python prompt_lesson.py --prompt 'Teach me how to calculate the sale price of an $80 backpack with 25% off. Explain the savings first.'
```

## How binary counts

[Video](how-binary-counts.mp4) · [Captions](binary.srt) · [Scene preview](binary-preview.jpg)

This is an authored 24-scene demonstration of the compositing engine. `binary_script.py` supplies the lesson, `binary_visual.py` draws the frames using Pillow and the V4 binary operator, and Kokoro `af_heart` narrates the script. It is not an end-to-end generation by a trained checkpoint. Caption and video timings are based on measured sentence audio. The animation within each scene follows its duration rather than word timestamps.

Run from the repository root with Python 3.13, Windows Segoe UI and Consolas or Linux DejaVu fonts:

```sh
python -m pip install -r media-requirements.txt
gh release download model-files-v1.0 -R thewh1teagle/kokoro-onnx -p kokoro-v1.0.int8.onnx -p voices-v1.0.bin -D build --skip-existing
python compose_lesson.py
python verify_lesson.py
```

The model assets come from Kokoro-ONNX's v1.0 model release. The compositor checks the model and voice file hashes before synthesis. Generated clips and speech live in `build/lesson-cache` and can be reused across edits. The video, preview, SRT and timeline go into `build/`. `verify_lesson.py --package` copies verified outputs here.
