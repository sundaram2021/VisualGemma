# How binary counts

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
