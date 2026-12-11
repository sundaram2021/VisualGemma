# First live Nebius batch

GitHub Actions run [48843039915](https://github.com/sundaram2021/VisualGemma/actions/runs/48843039915) generated one response per brief using Qwen3-30B-A3B-Instruct-2507. All four responses passed staging syntax and schema checks, with zero API or parsing failures. Source review found quality problems in all four, so this run contributed zero training rows.

| Brief | Source review finding | Narration words |
| --- | --- | ---: |
| Binary search miss | The narration places the value 14 at index 5. The code and array put it at index 4. The interval rectangle also sizes itself from individual glyph widths and ignores the array spacing. | 94 |
| Stack with two pops | The push animation replaces X with Y. After Y is removed, X remains invisible until the program writes it again at the end. The model needs to preserve the stack's state throughout. | 70 |
| Vector addition with a negative component | The copied arrow is shifted to the first tip and then moved again. The animation also uses raw scene coordinates for arrows instead of mapping values through its axes. | 112 |
| Frequency after six flips | The fraction strings use a single backslash escape in Python. Python parses the intended fraction command as a form-feed character followed by text. | 92 |

This review inspected the original candidate JSONL (available as an artifact on the run) and checked the source and spoken scripts. The generated scenes were not rendered. The pilot SFT export still contains the four original, rendered examples.
