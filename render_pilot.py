"""Render the bundled, trusted originals with a local Manim 0.19.0 install."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from pipeline import check_candidate, digest, index, read_jsonl, write_jsonl


def render(row, output, work):
    source = work / (row["id"] + ".py")
    source.write_text(row["code"], encoding="utf-8")
    command = [
        sys.executable, "-m", "manim", "-ql", "--disable_caching",
        "--media_dir", str(work / "media"), str(source), row["scene"],
    ]
    subprocess.run(command, cwd=work, check=True, timeout=120)
    clips = list((work / "media" / "videos" / source.stem).glob(f"*/{row['scene']}.mp4"))
    if len(clips) != 1:
        raise ValueError(f"expected one MP4 for {row['id']}, found {len(clips)}")
    raw_probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(clips[0]),
    ], timeout=15, text=True)
    probe = json.loads(raw_probe)
    if not probe.get("streams"):
        raise ValueError(f"no video stream for {row['id']}")
    duration = float(probe["format"]["duration"])
    with clips[0].open("rb") as stream:
        video_sha256 = file_digest(stream, "sha256").hexdigest()
    video = output / (row["id"] + ".mp4")
    video.write_bytes(clips[0].read_bytes())
    return {
        "id": row["id"], "fingerprint": digest(row), "success": True,
        "duration_seconds": duration, "video_sha256": video_sha256,
        "renderer": "manim-ce-0.19.0",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        from manim import __version__
    except ImportError:
        sys.exit("Install Manim Community 0.19.0 before rendering.")
    if __version__ != "0.19.0":
        sys.exit(f"Expected Manim Community 0.19.0, found {__version__}")
    rows = index(read_jsonl(root / "candidates.jsonl"), "id")
    splits = index(read_jsonl(root / "splits.jsonl"), "family")
    sources = index(read_jsonl(root / "sources.jsonl"), "source_id")
    for row in rows.values():
        status, _ = check_candidate(row, splits, sources)
        if status or row["source_id"] != "original-pilot":
            sys.exit(f"{row['id']}: {status or 'use only the bundled originals'}")
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    evidence = []
    with TemporaryDirectory(prefix="visualgemma-") as directory:
        for row in rows.values():
            try:
                evidence.append(render(row, output, Path(directory)))
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
                print(f"{row['id']}: {error}", file=sys.stderr)
                evidence.append({"id": row["id"], "fingerprint": digest(row), "success": False})
    write_jsonl(output / "renders.jsonl", evidence)
    return int(any(not row["success"] for row in evidence))


if __name__ == "__main__":
    sys.exit(main())
