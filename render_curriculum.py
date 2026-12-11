"""Render original curriculum rows and extract evidence for Nebius review."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from pipeline import digest, read_jsonl, write_jsonl
from render_pilot import render
from verify_curriculum import _lesson_literal

DEFAULT_FRACTIONS = (0.06, 0.20, 0.34, 0.48, 0.62, 0.76, 0.88, 0.97)


def frame_fractions(code, duration):
    """Step-aligned sample times for TRACE/CIRCLE lessons; default otherwise.

    TRACE/CIRCLE scenes spend a 0.6-0.65s heading then equal step cycles
    totalling 14.35s, so step k is centered at heading + (k+0.5)*14.35/n.
    Sampling those centers (plus open/close holds) shows the judge every
    taught state instead of missing transient steps at fixed fractions.
    """
    try:
        lesson = _lesson_literal(code)
    except Exception:
        return list(DEFAULT_FRACTIONS)
    if not (isinstance(lesson, tuple) and len(lesson) == 2 and isinstance(lesson[1], list)):
        return list(DEFAULT_FRACTIONS)
    steps = len(lesson[1])
    if not steps or duration <= 0:
        return list(DEFAULT_FRACTIONS)
    heading = 0.65
    centers = [(heading + (k + 0.5) * (14.35 / steps)) / duration for k in range(steps)]
    points = [0.03, *centers, 0.97]
    while len(points) < 8:  # insert midpoints of the widest gaps
        gaps = [(points[i + 1] - points[i], i) for i in range(len(points) - 1)]
        _, i = max(gaps)
        points.insert(i + 1, (points[i] + points[i + 1]) / 2)
    if len(points) > 8:
        picked = [points[round(i * (len(points) - 1) / 7)] for i in range(8)]
        points = list(dict.fromkeys(picked))
        while len(points) < 8:
            points.append(min(0.99, points[-1] + 0.01))
    return sorted(min(0.99, max(0.01, p)) for p in points[:8])


def evidence(row, output):
    out = output / row["id"]
    out.mkdir()
    try:
        with TemporaryDirectory(prefix="vg-lesson-") as name:
            result = render(row, out, Path(name))
        clip = out / (row["id"] + ".mp4")
        # Eight step-aligned frames so multi-step scenes are judged on the
        # states they actually teach, not on sampler luck.
        frames = []
        for index, fraction in enumerate(frame_fractions(row["code"], result["duration_seconds"]), 1):
            frame = out / f"frame-{index}.jpg"
            command = [
                "ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1", "-ss",
                str(result["duration_seconds"] * fraction), "-i", str(clip), "-frames:v", "1",
                "-vf", "scale=480:-1", "-threads", "1", str(frame),
            ]
            subprocess.run(command, check=True, timeout=20)
            frames.append(frame)
        from PIL import Image
        images = [Image.open(frame) for frame in frames]
        width, height = images[0].size
        sheet = Image.new("RGB", (width * 4, height * 2), "black")
        for position, image in enumerate(images):
            sheet.paste(image, ((position % 4) * width, (position // 4) * height))
        sheet.save(out / "contact.jpg", quality=88)
        for frame in frames:
            frame.unlink()
        return result
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"{row['id']}: {error}", flush=True)
        return {"id": row["id"], "fingerprint": digest(row), "success": False, "error": str(error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    rows = read_jsonl(args.candidates)
    if not rows or any(row.get("source_id") not in ("original-curriculum", "original-pilot") for row in rows):
        parser.error("only run this helper on trusted original lessons")
    from manim import __version__
    if __version__ != "0.19.0":
        parser.error("expected Manim 0.19.0")
    args.out.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        receipts = list(pool.map(lambda row: evidence(row, args.out), rows))
    write_jsonl(args.out / "renders.jsonl", receipts)
    print(json.dumps({"rendered": sum(row["success"] for row in receipts), "total": len(receipts)}))


if __name__ == "__main__":
    main()
