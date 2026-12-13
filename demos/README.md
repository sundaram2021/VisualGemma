# The Moon Game

[Watch](https://raw.githubusercontent.com/sundaram2021/VisualGemma/main/demos/moon-game.mp4) · [Gallery](moon-game-preview.jpg) · [Captions](moon-game.srt) · [Compare the earlier lesson](two-draws.mp4)

Mira and Jules play a night-market game with four red suns and four blue moons. The lesson moves from a prediction to physical pairing, a seven-door explanation, replacement, and a hidden draw. The counters are assumed equally likely. Under the hidden draw each color has probability 1/2 on the first draw, so the second-draw chance of blue is (4/7 + 3/7)/2 = 1/2. After a known red stays out the chance is 4/7.

This is a hand-directed production study with original character art, animation, dialogue and procedural music. The voices are synthetic Kokoro voices (af_heart, am_michael). Speech amplitude drives the host's mouth. Captions are optional and sentence timings within lines are approximate. The studio previews this cut; new user storyboards use the general-purpose renderer.

Using the media dependencies and model downloads below, run `python night_audio.py`, `python night_film.py --render`, then `python night_release.py --encode --package`. Render with Georgia and Segoe UI on Windows or DejaVu fallbacks on Linux. `night_audio.py` caches recordings; for changes to only the mix use `python night_film.py --mux` after generating the soundtrack, provided the cut timings did not change.

Design references: [3Blue1Brown's probability lesson](https://www.3blue1brown.com/lessons/bayes-theorem) (intuition before symbols), [TED-Ed's frog riddle](https://ed.ted.com/lessons/can-you-solve-the-frog-riddle-derek-abbott/digdeeper) (a choice before an explanation), and [Brame's educational video review](https://pmc.ncbi.nlm.nih.gov/articles/PMC5132380/) (signaling, conversational language and active prediction).

## V5: Backpack discount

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
