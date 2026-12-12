# V5 composition engine
"""Build a lesson from scene dictionaries and a frame(scene, p, index, total) renderer."""
import hashlib
import inspect
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import time

import av
import numpy as np
from PIL import Image
import soundfile as sf

import compose_lesson as base
from compose_lesson import FF, FPS, RATE, TICK, timestamp


def _layout(script, groups):
    parts = []
    cursor = 0
    for scene, group in zip(script, groups):
        marks = []
        end = 0
        for text, audio in group:
            begin = end + (4200 if marks else 7200)
            end = begin + len(audio)
            marks.append([begin, end, text])
        hold = 3*RATE if scene['headline'].startswith('Quiz:') else RATE//2
        frames = (end + hold + TICK - 1)//TICK
        parts.append(dict(scene=scene, start=cursor, frames=frames, marks=marks))
        cursor += frames
    return parts, cursor


def _faster(audio, speed):
    # Change tempo, not pitch. Measure the actual output of each filter invocation.
    raw = ['-f', 'f32le', '-ar', str(RATE), '-ac', '1']
    data = subprocess.check_output([FF, '-loglevel', 'error', *raw, '-i', 'pipe:0',
                                    '-af', f'atempo={speed}', *raw, 'pipe:1'],
                                   input=audio.astype('<f4', copy=False).tobytes())
    return np.frombuffer(data, dtype='<f4')


def _timeline(script):
    lines = [re.split(r'(?<=[.!?])\s+', scene['speech'].strip()) for scene in script]
    clips = iter(base.speech(text for group in lines for text in group))
    groups = [[(text, next(clips)) for text in group] for group in lines]
    parts, frames = _layout(script, groups)
    if frames > 600*FPS:
        spoken = sum(len(audio) for group in groups for _, audio in group)
        budget = spoken - (frames - 595*FPS)*TICK
        if budget <= 0:
            raise ValueError('Pauses alone exceed the lesson budget')
        groups = [[(text, _faster(audio, spoken/budget)) for text, audio in group]
                  for group in groups]
        parts, frames = _layout(script, groups)
    if frames > 600*FPS:
        raise ValueError(f'Lesson still too long: {frames/FPS}s')
    # Extend only end holds, in whole frames. Never stretch a cached waveform.
    extra = max(0, 300*FPS - frames)
    each, remainder = divmod(extra, len(parts))
    track = np.zeros((frames + extra)*TICK, dtype=np.float32)
    for i, (part, group) in enumerate(zip(parts, groups)):
        part['start'] += i*each + min(i, remainder)
        part['frames'] += each + (i < remainder)
        offset = part['start']*TICK
        for (begin, end, text), (_, audio) in zip(part['marks'], group):
            if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all() or not audio.any():
                raise ValueError('Invalid speech: ' + text)
            track[offset+begin:offset+end] = audio
    track *= .89 / np.max(np.abs(track))
    return parts, track


def _captions(parts):
    cues = []
    cursor = 0
    for part in parts:
        if part['start'] != cursor:
            raise ValueError('Noncontiguous scenes')
        previous = 0
        for begin, end, text in part['marks']:
            if not previous <= begin < end <= part['frames']*TICK:
                raise ValueError('Invalid cue: ' + text)
            a, b = cursor*TICK + begin, cursor*TICK + end
            cues.append(f'{len(cues)+1}\n{timestamp(a)} --> {timestamp(b)}\n{text}\n\n')
            previous = end
        cursor += part['frames']
    return ''.join(cues)


def _segments(parts, frame):
    paths = [Path(base.__file__).with_name(name) for name in
             ('binary_visual.py', 'trace_ops.py', 'compose_lesson.py')]
    renderer = []
    if frame is not base.frame:
        paths.append(Path(inspect.getfile(frame)))
        renderer = [frame.__module__, frame.__qualname__]
    version = renderer + [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]
    return [base.segment(i, len(parts), part, version,renderer=frame) for i, part in enumerate(parts)]


def _verify(movie, preview, timeline, srt, parts, reference):
    saved = json.loads(timeline.read_bytes())
    if saved != json.loads(json.dumps(parts)) or srt.read_text(encoding='utf8') != _captions(saved):
        raise ValueError('Timeline or subtitle mismatch')
    expected = sum(p['frames'] for p in saved)
    if len(reference) != expected*TICK or not 300*FPS <= expected <= 600*FPS:
        raise ValueError('Invalid lesson duration')
    stills = {p['start'] + int(.84*p['frames']): i for i, p in enumerate(saved)}
    sheet = Image.new('RGB', (4*384, 6*216))
    frames = samples = 0
    decoded = np.empty(len(reference) + TICK, dtype=np.float32)
    with av.open(str(movie)) as stream:
        video, audio = stream.streams.video[0], stream.streams.audio[0]
        codec = video.codec_context
        if (codec.width, codec.height, video.average_rate, audio.codec_context.sample_rate) != (1280, 720, FPS, RATE):
            raise ValueError('Incorrect stream format')
        vd, ad = (float(s.duration*s.time_base) for s in (video, audio))
        if abs(vd - expected/FPS) > .001 or abs(ad - vd) > 1/FPS:
            raise ValueError('Stream duration mismatch')
        for item in stream.decode(video, audio):
            if isinstance(item, av.VideoFrame):
                if item.pts is None or abs(item.time - frames/FPS) > .001:
                    raise ValueError(f'Video timestamp discontinuity at frame {frames}')
                if frames in stills:
                    i = stills[frames]
                    sheet.paste(item.to_image().resize((384, 216)), (i%4*384, i//4*216))
                frames += 1
            else:
                if item.pts is None or abs(item.time*RATE - samples) > .5:
                    raise ValueError(f'Audio timestamp discontinuity at sample {samples}')
                end = samples + item.samples
                if end > len(decoded) or len(item.layout.channels) != 1:
                    raise ValueError('Unexpected audio length or channel count')
                decoded[samples:end] = item.to_ndarray().reshape(-1)
                samples = end
    decoded = decoded[:samples]
    if frames != expected or abs(samples - frames*TICK) > TICK or not np.isfinite(decoded).all():
        raise ValueError('Invalid decoded media or drift')
    levels = []
    for part in saved:
        offset = part['start']*TICK
        for begin, end, text in part['marks']:
            cue = slice(offset+begin, offset+end)
            actual, target = decoded[cue], reference[cue]
            rms = float(np.sqrt(np.mean(actual**2)))
            if len(actual) != len(target) or rms < .004 or np.mean((actual-target)**2) > .5*rms**2:
                raise ValueError('Missing or misaligned speech: ' + text)
            levels.append(rms)
    sheet.save(preview, quality=94)
    return dict(frames=frames, seconds=vd, audio_seconds=ad, decoded_samples=samples,
                cues=len(levels), min_cue_rms=min(levels), peak=float(np.max(np.abs(decoded))))


def produce(script, frame, slug):
    """Render 24 scenes, publish verified files under build/, and return metrics."""
    started = time.monotonic()
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', slug):
        raise ValueError('Invalid lesson slug')
    script = list(script() if callable(script) else script)
    words = sum(len(s['speech'].split()) for s in script)
    if len(script) != 24 or not 760 <= words <= 810 or any(not s['speech'].strip() for s in script):
        raise ValueError(f'Expected 24 narrated scenes and 760–810 words; got {len(script)}, {words}')
    names = [slug + suffix for suffix in ('.mp4', '-preview.jpg', '-timeline.json', '.srt')]
    if slug.lower() in ('binary', 'how-binary-counts') and any((base.ROOT/n).exists() for n in names):
        raise FileExistsError('Choose a fresh slug to preserve binary artifacts')
    base.CACHE.mkdir(parents=True, exist_ok=True)
    parts, track = _timeline(script)
    clips = _segments(parts, frame)
    with TemporaryDirectory(dir=base.CACHE) as scratch:
        work = Path(scratch)
        movie, preview, timeline, srt = (work/n for n in names)
        timeline.write_text(json.dumps(parts, indent=2), encoding='utf8')
        srt.write_text(_captions(parts), encoding='utf8')
        sf.write(work/'track.wav', track, RATE)
        playlist = work/'parts.txt'
        playlist.write_text(''.join(f"file '../{p.name}'\n" for p, _ in clips), encoding='ascii')
        subprocess.run([FF, '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(playlist),
                        '-i', str(work/'track.wav'), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
                        '-movflags', '+faststart', str(movie)], check=True)
        metrics = _verify(movie, preview, timeline, srt, parts, track)
        for name in names:
            (work/name).replace(base.ROOT/name)
    metrics.update(scenes=len(parts), words=words, cache_hits=sum(hit for _, hit in clips),
                   bytes=(base.ROOT/names[0]).stat().st_size, elapsed=time.monotonic()-started)
    return metrics
