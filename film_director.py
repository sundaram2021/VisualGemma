# Film director
"""General illustrated-film renderer for VisualGemma lesson scenes.

Technique (generalised from night_film, no story reused): one continuous
parallax night-market setting, a slow crop-zoom camera push, host Mira
integrated at frame left with mouth/gesture driven by the speech envelope,
tactile puck/bag props on the foreground table, chapter title banners,
cross-dissolves through the setting between scenes, and no burned
subtitles (the caption track is a separate mov_text stream; the lower
table band stays visually quiet). Diagrams are borrowed from
studio_visual by cropping its panel (x 60..1220, y 151..521) and pinning
the panel into the market scene, so the lesson data stays identical to
the studio renderer while the framing stays cinematic.
"""
from functools import lru_cache
import hashlib
import json
import random
import re
import subprocess
import time
from math import sin, cos, pi
from pathlib import Path

import av
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from imageio_ffmpeg import get_ffmpeg_exe

import studio_visual
from compose_lesson import speech as _kokoro_speech
from lantern_art import GOLD, INK, bag, mira, puck, put, star
from night_film import market as _market

SIZE = (1920, 1080)
FPS = 24
RATE = 24000
TICK = RATE // FPS
FF = get_ffmpeg_exe()

MILK = '#ffefc9'
WOOD_TOP = 855
PANEL_POS = (735, 268)
PANEL_W = 1090
_POSES = {'point', 'think', 'listen', 'explain', 'open', 'hold'}
_PANEL_CACHE = {}


# ---------------------------------------------------------------- utilities
def ease(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def lerp(a, b, p):
    return a + (b - a) * p


def _font(size, face='title'):
    cache = _font.__dict__.setdefault('_cache', {})
    key = (size, face)
    if key not in cache:
        name, alt = {'title': ('georgiab', 'DejaVuSerif-Bold'),
                     'ink': ('georgiai', 'DejaVuSerif-Italic'),
                     'type': ('segoeuib', 'DejaVuSans-Bold')}[face]
        try:
            cache[key] = ImageFont.truetype(f'C:/Windows/Fonts/{name}.ttf', size)
        except OSError:
            try:
                cache[key] = ImageFont.truetype(alt + '.ttf', size)
            except OSError:
                cache[key] = ImageFont.load_default()
    return cache[key]


def _word(im, x, y, label, size=64, colour=MILK, face='title', limit=1180):
    d = ImageDraw.Draw(im)
    f = _font(size, face)
    length = f.getlength(str(label))
    if length > limit and length:
        f = _font(max(12, int(size * limit / length)), face)
    d.text((x, y), str(label), font=f, anchor='mm', fill=colour)
    return f


def _wood(d, top):
    d.rectangle((0, top, 1920, 1080), '#a45e3c')
    d.rectangle((0, top, 1920, top + 15), '#f0ae62')
    for j in range(3):
        y = top + 38 + j * 81
        d.line((0, y, 1920, y), '#76432f', 4)
        d.line((0, y + 5, 1920, y + 5), '#c7824b', 3)
    rng = random.Random(8)
    for _ in range(58):
        x, y = rng.uniform(-180, 1920), rng.uniform(top + 20, 1080)
        d.ellipse((x, y, x + rng.randrange(70, 270), y + 4), '#89472f')


def _market_large():
    cached = _market_large.__dict__.get('_im')
    if cached is None:
        cached = _market().resize((2040, 1148), Image.Resampling.LANCZOS)
        _market_large.__dict__['_im'] = cached
    return cached


ACTIVE_STYLE = 'night-market'


@lru_cache(None)
def _plate(name):
    path = Path('assets/photo') / (name + '.jpg')
    im = Image.open(path).convert('RGB')
    scale = max(2040 / im.width, 1148 / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.Resampling.LANCZOS)
    x = (im.width - 2040) // 2
    y = (im.height - 1148) // 2
    return im.crop((x, y, x + 2040, y + 1148))


@lru_cache(None)
def _gradient(top, bottom):
    im = Image.new('RGB', (2040, 1148), top)
    d = ImageDraw.Draw(im)
    trgb = tuple(int(top[i:i + 2], 16) for i in (1, 3, 5))
    brgb = tuple(int(bottom[i:i + 2], 16) for i in (1, 3, 5))
    for y in range(1148):
        f = y / 1147
        d.line((0, y, 2040, y), tuple(round(a + (b - a) * f) for a, b in zip(trgb, brgb)))
    return im


def _background(t, p):
    """Parallax crop of the active style's continuous setting."""
    from style_packs import get_style
    back = get_style(ACTIVE_STYLE)['background']
    if back.startswith('plate:'):
        big = _plate(back.split(':', 1)[1])
        wood_top = None
    elif back == 'gradient-dark':
        big = _gradient('#0b0f14', '#131a22')
    elif back == 'gradient-bright':
        big = _gradient('#8fe3cf', '#f9f3df')
    else:
        big = _market_large()
    ox = int(round(60 + 34 * (0.5 - p) + 10 * sin(t * 0.30)))
    oy = int(round(34 + 14 * (0.5 - p) + 6 * sin(t * 0.23)))
    ox = max(0, min(120, ox))
    oy = max(0, min(68, oy))
    im = big.crop((ox, oy, ox + 1920, oy + 1080)).copy()
    if not back.startswith('plate:') and back != 'gradient-dark' and back != 'gradient-bright':
        d = ImageDraw.Draw(im)
        lights = range(11)  # string lights, gently swaying
    else:
        lights = ()
    d = ImageDraw.Draw(im)
    for i in lights:
        x = 135 + i * 164 + int(18 * sin(t * 0.6 + i))
        y = 281 + int(178 * (1 + sin(i * 17 + t * 0.56)))
        star(d, x, y, 4 + 5 * (1 + sin(i + 2 * t)), GOLD)
    return im


# ---------------------------------------------------------------- diagrams
def _panel(scene, p, idx, total):
    """studio_visual diagram panel, cropped and pinned into the film."""
    kind = scene.get('kind', 'cards')
    data = scene.get('data')
    supported = set(getattr(studio_visual, '_RENDER', {})) | {'cards', 'chain', 'dots'}
    if kind not in supported:
        if isinstance(data, (list, tuple)):
            kind, data = 'cards', list(data)[:8]
        else:
            kind, data = 'equation', [str(data)]
    quant = round(min(1.0, max(0.0, p)) * 60)
    key = (idx, total, quant, scene.get('chapter'), scene.get('headline'),
           scene.get('takeaway'), kind, repr(data))
    hit = _PANEL_CACHE.get(key)
    if hit is not None:
        return hit
    adapter = dict(chapter=str(scene.get('chapter', '')),
                   headline=str(scene.get('headline', '')),
                   kind=kind, data=data,
                   takeaway=str(scene.get('takeaway', '')))
    full = studio_visual.frame(adapter, quant / 60, idx, max(1, total))
    box = (60, 151, 950, 515) if kind == 'graph' else (60, 151, 1220, 515)
    panel = full.crop(box)
    h = round(PANEL_W * panel.height / panel.width)
    panel = panel.resize((PANEL_W, h), Image.Resampling.LANCZOS)
    if len(_PANEL_CACHE) > 1024:
        _PANEL_CACHE.clear()
    _PANEL_CACHE[key] = panel
    return panel


def _pin_panel(im, panel):
    x, y = PANEL_POS
    w, h = panel.size
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x - 6, y + 10, x + w + 14, y + h + 18), 30, '#0a1a28')
    d.rounded_rectangle((x - 16, y - 16, x + w + 16, y + h + 16), 30, '#502c29')
    d.rounded_rectangle((x - 16, y - 16, x + w + 16, y + h + 16), 30, outline=GOLD, width=4)
    im.paste(panel, (x, y))
    return x, y, w, h


def _default_pose(scene):
    pose = scene.get('pose')
    if pose in _POSES:
        return pose
    if str(scene.get('headline', '')).lower().startswith('quiz'):
        return 'think'
    return {'graph': 'point', 'chain': 'point', 'equation': 'explain',
            'cards': 'explain', 'dots': 'explain'}.get(scene.get('kind'), 'explain')


def _chapter_banner(im, scene, j, frames):
    """Fading chapter title card across the top of the diagram area."""
    fade_in = ease(j / 12)
    remaining = frames - j
    fade_out = ease(remaining / 20) if remaining < 22 else 1.0
    alpha = int(215 * min(fade_in, fade_out))
    if alpha <= 4:
        return
    layer = Image.new('RGBA', SIZE, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((720, 40, 1835, 124), 26, (13, 32, 46, alpha),
                        outline=(255, 195, 83, alpha), width=4)
    d.text((1277, 82), str(scene.get('chapter', '')), font=_font(46, 'title'),
           anchor='mm', fill=(255, 239, 201, alpha))
    im.paste(layer, (0, 0), layer)


# ---------------------------------------------------------------- frame
def _graph_film(im, data, p):
    """Native full-scale weighted graph: large nodes, edges and cost pills."""
    edges, path = data[0], data[1]
    distances = data[2] if len(data) > 2 else {}
    nodes = list(dict.fromkeys(x for e in edges for x in e[:2]))
    cx, cy, rx, ry = 1280, 440, 390, 150
    pos = {}
    for i, v in enumerate(nodes):
        a = pi + 2 * pi * i / len(nodes)
        pos[v] = (cx + rx * cos(a), cy + ry * sin(a))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((725, 258, 1835, 626), 28, '#f3f7fb', outline=GOLD, width=4)
    active = [frozenset(pair) for pair in zip(path, path[1:])]
    appear = int(len(edges) * ease(min(1.0, p * 1.6)))
    for i, (u, v, w) in enumerate(edges):
        if i >= appear:
            continue
        a, b = pos[u], pos[v]
        hot = frozenset((u, v)) in active
        d.line([a, b], GOLD if hot else '#9daec4', 10 if hot else 5)
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        f = _font(36, 'type')
        label = str(w)
        tw = f.getlength(label) + 30
        d.rounded_rectangle((mx - tw / 2, my - 26, mx + tw / 2, my + 26), 13, INK if hot else '#405ac5')
        d.text((mx, my), label, font=f, anchor='mm', fill='white')
    for v, (x, y) in pos.items():
        r = 47
        d.ellipse((x - r, y - r, x + r, y + r), INK if v not in path else '#157568', outline=GOLD, width=5)
        d.text((x, y), str(v), font=_font(44, 'type'), anchor='mm', fill='white')
        if v in distances:
            label = f'{v}: {distances[v]}'
            f = _font(30, 'type')
            tw = f.getlength(label) + 24
            py = y - 75 if y > 440 else y + 75
            py = max(285, min(py, 600))
            d.rounded_rectangle((x - tw / 2, py - 21, x + tw / 2, py + 21), 10, GOLD)
            d.text((x, py), label, font=f, anchor='mm', fill=INK)


def compose_frame(scene, idx, total, p=0.78, t=0.0, vol=0.0, j=0, frames=240,
                  first_in_chapter=False, last=False, global_frame=0):
    """One cinematic frame: market, Mira left, diagram right, props front."""
    p = max(0.0, min(1.0, p))
    im = _background(t, p)
    if scene.get('kind') == 'graph':
        _graph_film(im, scene.get('data'), p)
        px, py, pw, ph = 735, 268, 1100, 358
    else:
        panel = _panel(scene, p, idx, total)
        px, py, pw, ph = _pin_panel(im, panel)

    cx = px + pw // 2
    _hw = _font(58, 'title').getlength(str(scene.get('headline', '')))
    _hw = min(_hw, pw)
    _hd = ImageDraw.Draw(im)
    _hd.rounded_rectangle((cx - _hw / 2 - 26, py - 104, cx + _hw / 2 + 26, py - 20), 20, '#081826')
    _word(im, cx, py - 62, scene.get('headline', ''), 58, MILK, 'title', limit=pw)
    dock = ImageDraw.Draw(im)
    dock.line((px + 30, py - 28, px + pw - 30, py - 28), GOLD, 4)
    takeaway = str(scene.get('takeaway', ''))
    if takeaway:
        _word(im, cx, py + ph + 52, takeaway, 39, GOLD, 'ink', limit=pw)
    # Tactile progress puck travelling under the panel, synced to scene progress.
    puck(im, lerp(px + 30, px + pw - 30, p), py + ph + 14 + 3 * sin(t * 3), 15, p > .5)

    # Host by style: full illustrated Mira, photoreal presenter inset, or none.
    from style_packs import get_style
    host_mode = get_style(ACTIVE_STYLE)['host']
    if host_mode == 'full':
        h = 720
        mira(im, -165, 935 - h + int(6 * sin(t * 1.6)), h, t, float(vol),
             _default_pose(scene), 0 if _default_pose(scene) == 'think' else 1)
    elif host_mode == 'inset-photo':
        inset = Image.open('assets/photo/presenter.jpg').convert('RGB').resize((330, 330), Image.Resampling.LANCZOS)
        mask = Image.new('L', inset.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, 330, 330), 42, fill=255)
        bob = int(5 * sin(t * 1.6))
        im.paste(inset, (58, 560 + bob), mask)
        rim = ImageDraw.Draw(im)
        rim.rounded_rectangle((58, 560 + bob, 388, 890 + bob), 42, outline=GOLD, width=5)

    # Foreground table + tactile props (visual only; bottom band stays quiet).
    d = ImageDraw.Draw(im)
    _wood(d, WOOD_TOP)
    put(im, bag(230), 1640, 872)                       # prop bag, bottom right
    puck(im, 1362 + 5 * sin(t * 2.2), 962 + 4 * sin(t * 3.1), 46, False)
    puck(im, 1504 + 5 * sin(t * 2.7), 962 + 4 * sin(t * 2.6), 46, True)

    if first_in_chapter:
        _chapter_banner(im, scene, j, frames)
    if last:
        tail = frames - j
        if 0 <= tail < 22:
            im = Image.blend(im, Image.new('RGB', SIZE, INK), ease((22 - tail) / 22) * .92)
    return im


def preview_frame(scene, index=0, total=1, p=0.78, t=0.0, vol=0.5):
    return compose_frame(scene, index, total, p=p, t=t, vol=vol)


def _cue_progress(part, j):
    """Map frame time to sentence progress so visual reveals land on the spoken cue."""
    marks = part.get('marks') or []
    if not marks:
        return min(1.0, j / max(1, part['voice']))
    local = j / FPS
    base = part['start'] / FPS
    for i, (a, b, _txt) in enumerate(marks):
        if local + base < b:
            frac = 0.0 if b <= a else max(0.0, min(1.0, (local + base - a) / (b - a)))
            return (i + frac) / len(marks)
    return 1.0


def _frame_for_part(part, j):
    scene = part.get('scene', part)
    idx, total = part.get('_index', 0), part.get('_total', 1)
    voice = max(1, part['voice'])
    p = _cue_progress(part, j)
    vol = part['mouth'][j] if part.get('speaker') == 'Mira' and j < len(part.get('mouth', [])) else 0.0
    global_frame = part['start'] + j
    t = global_frame / FPS
    im = compose_frame(scene, idx, total, p=p, t=t, vol=vol, j=j,
                       frames=part['frames'], first_in_chapter=part.get('_chapter_start', False),
                       last=part.get('_last', False), global_frame=global_frame)
    # Smooth dissolves through the continuous setting at every cut.
    fade = 10
    if j < fade:
        bg = _background(t, p)
        w = (1 - ease(j / fade)) * 0.82
        im = Image.blend(bg, im, 1 - w)
    tail = part['frames'] - j
    if 0 < tail <= fade and not part.get('_last'):
        bg = _background(t, p)
        w = ease((fade - tail + 1) / fade) * 0.82
        im = Image.blend(im, bg, w)
    # Slow camera push: a restrained crop zoom, continuous across the film.
    depth = int(round(20 + 14 * sin(t * 0.45) + 10 * ease(p)))
    if depth > 2:
        im = im.resize(SIZE, Image.Resampling.BILINEAR,
                       box=(depth, depth * 9 / 16, 1920 - depth, 1080 - depth * 9 / 16))
    return im


# ---------------------------------------------------------------- audio
def _trim(audio):
    active = np.flatnonzero(np.abs(audio) > .006)
    if not len(active):
        raise ValueError('silent speech clip')
    audio = audio[max(0, active[0] - 1200):active[-1] + 1800].copy()
    # Peak-cap only: per-clip RMS normalization caused audible level jumps between sentences.
    peak = np.max(np.abs(audio)) or 1.0
    if peak > .86:
        audio *= .86 / peak
    fade = min(720, len(audio) // 4)
    if fade:
        ramp = np.linspace(0, 1, fade)
        audio[:fade] *= ramp
        audio[-fade:] *= ramp[::-1]
    return audio.astype('float32')


def _sentences(text):
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', str(text).strip()) if s.strip()]


def _stamp_sample(sample):
    s, ms = divmod(round(sample * 1000 / RATE), 1000)
    return f'{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02},{ms:03}'


def prepare_audio(scenes, slug='film'):
    """Kokoro (af_heart .78 via compose_lesson cache) + measured timeline.

    Returns (parts, track, srt_text). Parts carry per-frame mouth envelopes
    sampled from the dry speech only, so Mira's lips/gesture follow voice.
    """
    chapters = []
    parts, segments, captions = [], [], []
    pos = 0
    for idx, scene in enumerate(scenes):
        speaker = scene.get('speaker', 'Mira')
        if speaker not in (None, 'Mira'):
            raise ValueError(f'film_director has one host; speaker must be Mira: {speaker!r}')
        sents = _sentences(scene.get('speech', ''))
        if not sents:
            raise ValueError(f'scene {idx} has no speech')
        clips = [_trim(a) for a in _kokoro_speech(sents)]
        lead = 14 if idx == 0 else (9 if scene.get('chapter') != scenes[idx - 1].get('chapter') else 3)
        pause = 4200
        seg_samples = lead * TICK
        marks = []
        for sentence, audio in zip(sents, clips):
            seg_samples += pause
            marks.append((seg_samples, seg_samples + len(audio), sentence))
            seg_samples += len(audio)
            pause = 0 if sentence == sents[-1] else 4200
        voice = (seg_samples + TICK - 1) // TICK
        quiz = str(scene.get('headline', '')).lower().startswith('quiz')
        hold = 36 if idx == len(scenes) - 1 else (60 if quiz else 12)
        frames = voice + hold
        segment = np.zeros(frames * TICK, dtype='float32')
        for (a, b, _), audio in zip(marks, clips):
            segment[a:a + len(audio)] = audio
        segments.append(segment)
        env = np.sqrt(np.mean(segment.reshape(frames, TICK) ** 2, axis=1))
        mouth = np.clip(np.convolve(env, [.18, .64, .18], 'same') * 6, 0, 1)
        chapter_start = idx == 0 or scene.get('chapter') != scenes[idx - 1].get('chapter')
        part = dict(scene=dict(scene), chapter=scene.get('chapter'), headline=scene.get('headline'),
                    kind=scene.get('kind'), data=scene.get('data'), takeaway=scene.get('takeaway'),
                    speaker='Mira', start=pos, voice=voice, frames=frames, hold=hold,
                    mouth=mouth.round(2).tolist(),
                    marks=[[round((pos * TICK + a) / TICK, 3), round((pos * TICK + b) / TICK, 3), txt]
                           for a, b, txt in marks],
                    _index=idx, _total=len(scenes), _chapter_start=chapter_start,
                    _last=idx == len(scenes) - 1)
        parts.append(part)
        for a, b, txt in marks:
            captions.append(f"{len(captions) + 1}\n{_stamp_sample(pos * TICK + a)} --> "
                            f"{_stamp_sample(pos * TICK + b)}\nMira: {txt}")
        pos += frames
    track = np.concatenate(segments) if segments else np.zeros(0, dtype='float32')
    return parts, track, '\n\n'.join(captions) + ('\n' if captions else '')


def film_score(track, parts):
    """Original sparse score; events keyed by scene kind / chapter turns."""
    rng = np.random.default_rng(20261213)
    bed = np.zeros_like(track)
    def note(at, hz, volume, duration=1.1, wood=False):
        j = int(round(at * RATE))
        if j >= len(bed):
            return
        t = np.arange(min(len(bed) - j, int(duration * RATE))) / RATE
        phase = 2 * np.pi * hz * t
        tone = np.sin(phase) + .26 * np.sin(2.01 * phase) + .12 * np.sin(3.99 * phase)
        if wood:
            tone = tone + np.convolve(rng.normal(0, .32, len(t)), np.ones(6) / 6, 'same')
        bed[j:j + len(t)] += volume * tone * (1 - np.exp(-t * 300)) * np.exp(-7 * t / duration)
    motif = [293.66, 440.0, 587.33, 659.26]
    for part in parts:
        at = part['start'] / FPS
        voice_s = part['voice'] / FPS
        kind = str(part.get('kind', ''))
        if part.get('_chapter_start'):
            for i, hz in enumerate(motif):
                note(at + .19 * i, hz, .04, 1.75)
            note(at, 146.83, .032, 2.3)
        if kind == 'graph':
            note(at + voice_s * .55, 330.0, .05, .18, True)
            note(at + .3, 220.0, .028, 1.4)
        if kind == 'equation':
            note(at + voice_s * .5, 340.0, .055, .15, True)
            note(at + voice_s * .78, 523.25, .03, .9)
        if kind in ('chain', 'cards', 'dots', 'bars'):
            for f in (.3, .55, .8):
                note(at + voice_s * f, 440.0, .038, .3, True)
        if kind == 'plot':
            note(at + voice_s * .6, 392.0, .045, .5)
        if str(part.get('headline', '')).lower().startswith('quiz'):
            note(at + voice_s * .82, 329.63, .04, 1.1)
        if part.get('_last'):
            end_at = at + voice_s - .4
            for i, hz in enumerate([440.0, 369.99, 329.63, 293.66]):
                note(end_at + .19 * i, hz, .045, 1.75)
        elif part['hold'] >= 48:
            note(at + voice_s + .25, 659.26, .026, 1.2)
    mix = track + bed
    peak = np.max(np.abs(mix)) if len(mix) else 1.0
    return mix * (.88 / peak) if peak else mix


# ---------------------------------------------------------------- render
def _public_part(part):
    return {k: v for k, v in part.items() if not k.startswith('_')}


def render_preview(scenes, slug, outdir='build', indices=None):
    """Contact-sheet preview from still frames only (no audio, no full render)."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    chosen = list(range(len(scenes))) if indices is None else list(indices)
    cols = 4
    rows = max(1, (len(chosen) + cols - 1) // cols)
    sheet = Image.new('RGB', (cols * 384, rows * 216))
    _PANEL_CACHE.clear()
    for n, idx in enumerate(chosen):
        scene = scenes[idx]
        first = idx == 0 or scene.get('chapter') != scenes[idx - 1].get('chapter')
        im = compose_frame(scene, idx, len(scenes), p=.78, t=idx * 7.31,
                           vol=.55 if idx % 2 else .25, j=30, frames=240,
                           first_in_chapter=first)
        sheet.paste(im.resize((384, 216), Image.Resampling.LANCZOS),
                    ((n % cols) * 384, (n // cols) * 216))
    dest = outdir / f'{slug}-preview.jpg'
    sheet.save(dest, quality=92)
    return dest


def _render_picture(parts, tmp):
    command = [FF, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', '1920x1080', '-r', str(FPS), '-i', 'pipe:0',
               '-vcodec', 'libx264', '-preset', 'veryfast', '-crf', '17',
               '-pix_fmt', 'yuv420p', '-threads', '4', str(tmp)]
    began = time.monotonic()
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        for i, part in enumerate(parts):
            for j in range(part['frames']):
                proc.stdin.write(_frame_for_part(part, j).tobytes())
            print(f"[{i + 1}/{len(parts)}] {part.get('headline', '')}", flush=True)
    if proc.returncode:
        raise RuntimeError('encoding failed')
    print('Rendered picture in', round(time.monotonic() - began), 'seconds', flush=True)


def _chapter_names(parts):
    return list(dict.fromkeys(p['chapter'] for p in parts if p.get('chapter')))


def _ffmeta_escape(text):
    return (str(text).replace('\\', '\\\\').replace('=', '\\=')
            .replace(';', '\\;').replace('#', '\\#').replace('\n', ' '))


def _mux(parts, slug, outdir, picture, mix_wav, srt):
    names = _chapter_names(parts)
    starts, seen = [], set()
    for p in parts:
        if p.get('chapter') and p['chapter'] not in seen:
            seen.add(p['chapter'])
            starts.append((p['chapter'], p['start']))
    total = sum(p['frames'] for p in parts)
    meta = outdir / f'.{slug}-chapters.txt'
    meta.write_text(';FFMETADATA1\n' + ''.join(
        f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={round(a * 1000 / FPS)}\n'
        f'END={round(b * 1000 / FPS)}\ntitle={_ffmeta_escape(name)}\n'
        for (name, a), (_, b) in zip(starts, starts[1:] + [('', total)])), encoding='utf8')
    intermediate = outdir / f'.{slug}-sound.mp4'
    movie = outdir / f'{slug}.mp4'
    subprocess.run([FF, '-loglevel', 'error', '-y', '-i', str(picture), '-i', str(mix_wav),
                    '-i', str(srt), '-map', '0:v', '-map', '1:a', '-map', '2:s',
                    '-c:v', 'copy', '-video_track_timescale', '24000',
                    '-c:a', 'aac', '-b:a', '160k', '-ar', '48000',
                    '-af', 'highpass=f=60,volume=3dB,alimiter=limit=0.68:attack=6:release=90:level=false:latency=true',
                    '-c:s', 'mov_text', '-metadata:s:s:0', 'language=eng',
                    str(intermediate)], check=True)
    subprocess.run([FF, '-loglevel', 'error', '-y', '-i', str(intermediate), '-i', str(meta),
                    '-map', '0', '-map_chapters', '1', '-c', 'copy',
                    '-metadata', f'title={slug} | VisualGemma',
                    '-movflags', '+faststart', str(movie)], check=True)
    for junk in (intermediate, meta):
        junk.unlink(missing_ok=True)
    return movie


def build(scenes, slug, outdir='build', style='night-market'):
    """Synthesize, score, render 1920x1080@24, mux, preview and verify."""
    global ACTIVE_STYLE
    from style_packs import get_style
    ACTIVE_STYLE = get_style(style)['name']
    if not scenes:
        raise ValueError('no scenes')
    for i, scene in enumerate(scenes):
        for key in ('chapter', 'headline', 'kind', 'data', 'speech', 'takeaway'):
            if key not in scene:
                raise ValueError(f'scene {i} missing {key}')
        if scene.get('speaker', 'Mira') not in (None, 'Mira'):
            raise ValueError(f'scene {i}: only Mira speaks')
        if 'pose' in scene and scene['pose'] not in _POSES:
            raise ValueError(f'scene {i}: unknown pose {scene["pose"]!r}')
    slug = re.sub(r'[^A-Za-z0-9_-]+', '-', str(slug)).strip('-') or 'film'
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    _PANEL_CACHE.clear()

    parts, track, srt_text = prepare_audio(scenes, slug)
    (outdir / f'{slug}.srt').write_text(srt_text, encoding='utf8')
    timeline = [_public_part(p) for p in parts]
    (outdir / f'{slug}-timeline.json').write_text(json.dumps(timeline), encoding='utf8')

    mix_wav = outdir / f'.{slug}-mix.wav'
    sf.write(mix_wav, film_score(track, parts), RATE)
    picture = outdir / f'.{slug}-picture.mp4'
    try:
        _render_picture(parts, picture)
        movie = _mux(parts, slug, outdir, picture, mix_wav, outdir / f'{slug}.srt')
    finally:
        picture.unlink(missing_ok=True)
        mix_wav.unlink(missing_ok=True)

    # Preview sheet from voice midpoints, like night_film.gallery.
    cols = 4
    rows = max(1, (len(parts) + cols - 1) // cols)
    sheet = Image.new('RGB', (cols * 384, rows * 216))
    for i, part in enumerate(parts):
        j = min(part['frames'] - 1, round(.78 * part['voice']))
        sheet.paste(_frame_for_part(part, j).resize((384, 216), Image.Resampling.LANCZOS),
                    ((i % cols) * 384, (i // cols) * 216))
    sheet.save(outdir / f'{slug}-preview.jpg', quality=92)

    report = verify(slug, outdir, parts=[_public_part(p) for p in parts])
    report.update(movie=str(movie), srt=str(outdir / f'{slug}.srt'),
                  timeline=str(outdir / f'{slug}-timeline.json'),
                  preview=str(outdir / f'{slug}-preview.jpg'),
                  words=sum(len(_sentences(s['speech'])) and len(str(s['speech']).split()) for s in scenes))
    print(json.dumps({k: report[k] for k in ('frames', 'seconds', 'chapters', 'scenes')}), flush=True)
    return report


# ---------------------------------------------------------------- verify
def verify(slug, outdir='build', parts=None):
    """Like night_release.verify: frames, durations, chapters, RMS cues."""
    # tolerate verify(movie_path, parts)
    if isinstance(outdir, (list, tuple)) and parts is None:
        parts = list(outdir)
        movie = Path(slug)
        outdir = movie.parent
        slug = movie.stem
    else:
        movie = Path(outdir) / f'{slug}.mp4'
        outdir = Path(outdir)
    if parts is None:
        timeline_path = outdir / f'{slug}-timeline.json'
        if not timeline_path.exists():
            raise ValueError(f'missing timeline {timeline_path}')
        parts = json.loads(timeline_path.read_text(encoding='utf8'))
    if not movie.exists():
        raise ValueError(f'missing movie {movie}')
    expected = sum(int(p['frames']) for p in parts)
    names = _chapter_names(parts)
    midpoints = {p['start'] + round(.77 * p['voice']): i for i, p in enumerate(parts)}
    count = 0
    with av.open(str(movie)) as media:
        if not media.streams.video or not media.streams.audio:
            raise ValueError('missing streams')
        video, audio = media.streams.video[0], media.streams.audio[0]
        if (video.codec_context.width, video.codec_context.height) != SIZE:
            raise ValueError('unexpected video size')
        rate = video.average_rate
        if rate is None or abs(float(rate) - FPS) > 0.01:
            raise ValueError(f'unexpected frame rate {rate}')
        if names:
            chapters = media.chapters()
            titles = [c['metadata'].get('title') for c in chapters]
            if titles != names:
                raise ValueError(f'wrong chapters {titles} != {names}')
            for chapter, name in zip(chapters, names):
                pos = next(p['start'] for p in parts if p['chapter'] == name)
                if abs(chapter['start'] * chapter['time_base'] - pos / FPS) > .01:
                    raise ValueError(f'chapter offset {name}')
        for stream, label in ((video, 'video'), (audio, 'audio')):
            if stream.duration is None or abs(float(stream.duration * stream.time_base) - expected / FPS) > .06:
                raise ValueError(f'{label} duration mismatch')
        if not media.streams.subtitles:
            raise ValueError('caption track missing')
        for f in media.decode(video):
            if abs(f.time - count / FPS) > .002:
                raise ValueError(f'video gap at {count}')
            count += 1
        if count != expected:
            raise ValueError(f'frame count {count} != {expected}')
    raw = subprocess.check_output([FF, '-loglevel', 'error', '-i', str(movie),
                                   '-map', '0:a:0', '-ar', str(RATE), '-f', 'f32le', '-'])
    signal = np.frombuffer(raw, dtype='<f4')
    if abs(len(signal) - expected * TICK) > TICK or not np.isfinite(signal).all():
        raise ValueError('audio length mismatch')
    rms_min = 1.0
    for p in parts:
        a = int(p['start']) * TICK
        chunk = signal[a:a + int(p['voice']) * TICK]
        rms = float(np.sqrt(np.mean(chunk ** 2))) if len(chunk) else 0.0
        rms_min = min(rms_min, rms)
        if rms < .01:
            raise ValueError(f"silent cue: {p.get('headline', '')}")
    preview = outdir / f'{slug}-preview.jpg'
    if not preview.exists():
        raise ValueError(f'missing preview {preview}')
    return dict(frames=count, seconds=round(count / FPS, 3), size=list(SIZE), fps=FPS,
                chapters=names, scenes=len(parts), rms_min=round(rms_min, 5),
                sha256=hashlib.sha256(movie.read_bytes()).hexdigest()[:16])


__all__ = ['build', 'verify', 'prepare_audio', 'film_score', 'compose_frame',
           'preview_frame', 'render_preview']
