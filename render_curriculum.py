"""Render original curriculum rows and extract evidence for Nebius review."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from pipeline import digest, read_jsonl, write_jsonl
from render_pilot import render


def evidence(row, output):
    out = output / row["id"]
    out.mkdir()
    try:
        with TemporaryDirectory(prefix="vg-lesson-") as name:
            result = render(row, out, Path(name))
        clip = out / (row["id"] + ".mp4")
        frames = []
        for index, fraction in enumerate((0.18, 0.43, 0.68, 0.88), 1):
            frame = out / f"frame-{index}.jpg"
            command = [
                "ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1", "-ss",
                str(result["duration_seconds"] * fraction), "-i", str(clip), "-frames:v", "1",
                "-vf", "scale=480:-1", "-threads", "1", str(frame),
            ]
            subprocess.run(command, check=True, timeout=20)
            frames.append(frame)
        command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-filter_complex_threads", "1"]
        for frame in frames:
            command.extend(["-i", str(frame)])
        command.extend([
            "-filter_complex", "xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0",
            "-frames:v", "1", "-threads", "1", "-q:v", "3", str(out / "contact.jpg"),
        ])
        subprocess.run(command, check=True, timeout=20)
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
