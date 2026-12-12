# V5 visual layer
"""Seekable Pillow frames for the binary lesson."""
from functools import lru_cache
from math import sin, pi

from PIL import Image, ImageDraw, ImageFont

import trace_ops


WHITE = '#f3f8ff'
MUTED = '#a1b6d3'
MINT = '#56f3ce'
GOLD = '#ffce72'
LINE = '#314869'
PANEL = '#122540'
SUPERSCRIPT = '⁰¹²³⁴⁵⁶⁷⁸'


@lru_cache(maxsize=96)
def _font(face, size):
    windows, linux = {
        'regular': ('segoeui', 'DejaVuSans'),
        'bold': ('segoeuib', 'DejaVuSans-Bold'),
        'mono': ('consola', 'DejaVuSansMono'),
    }[face]
    try:
        return ImageFont.truetype(f'C:/Windows/Fonts/{windows}.ttf', size)
    except OSError:
        return ImageFont.truetype(linux + '.ttf', size)


def _text(draw, x, y, text, size, color=WHITE, width=1120, face='bold', left=False):
    text = str(text)
    font = _font(face, size)
    while True:
        l, t, r, b = font.getbbox(text)
        if r - l <= width or size <= 1:
            break
        size = max(1, min(size - 1, int(size * width / (r - l))))
        font = _font(face, size)
    x -= l if left else (l + r) / 2
    draw.text((round(x), round(y - (t + b) / 2)), text, color, font)


@lru_cache(maxsize=1)
def _background():
    image = Image.new('RGB', (1280, 720), '#060d1c')
    draw = ImageDraw.Draw(image)
    for y in range(616):
        light = max(0, 1 - abs(y - 280) / 336)
        draw.line((0, y, 1279, y), (6 + int(6*light), 13 + int(15*light), 28 + int(26*light)))
    for x in range(16, 1280, 32):
        for y in range(176, 520, 32):
            draw.point((x, y), '#33496a')
    draw.line((76, 532, 1204, 532), LINE, 2)
    return image


def _ease(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def _cards(draw, items, focus, lift):
    pitch = min(202, 1120 // len(items))
    half = pitch // 2 - 8
    for i, (top, bottom, on) in enumerate(items):
        x = round(640 + (i - (len(items) - 1) / 2) * pitch)
        y = 196 - round(12 * lift(i))
        active = i == focus
        accent = GOLD if active else MINT if on else LINE
        fill = '#303047' if active else '#103b46' if on else PANEL
        draw.rounded_rectangle((x-half, y+7, x+half, y+189), 20, '#061021')
        draw.rounded_rectangle((x-half, y, x+half, y+182), 20, fill, accent, 3 if active else 2)
        draw.line((x-half+16, y+114, x+half-16, y+114), accent, 2)
        _text(draw, x, y+58, top, 72, accent if active or on else MUTED, 2*half-20)
        _text(draw, x, y+148, bottom, 35, WHITE if active or on else MUTED, 2*half-20, 'mono')


def _bits(draw, digits, p):
    weights = [1 << i for i in reversed(range(len(digits)))]
    items = [(bit, weight, bit == '1') for bit, weight in zip(digits, weights)]
    cursor = p * len(items) / .84
    focus = int(cursor)
    _cards(draw, items, focus, lambda i: sin(pi * (cursor-i)) if i == focus else 0)
    terms = [str(w) for _, w, on in items[:focus+1] if on]
    value = sum(w for _, w, on in items[:focus+1] if on)
    _text(draw, 640, 456, (' + '.join(terms) or '0') + f' = {value}', 48, MINT)


def _count(draw, bounds, p):
    start, end = bounds
    count = end - start + 1
    step = min(int(p * count), count - 1)
    value = start + step
    digits = f'{value:05b}'
    previous = f'{max(start, value-1):05b}'
    pulse = 1 - _ease((p * count - step) * 2)
    items = [(bit, 16 >> i, bit == '1') for i, bit in enumerate(digits)]
    _cards(draw, items, None, lambda i: pulse if not step or digits[i] != previous[i] else 0)
    pitch = min(148, 1036 // count)
    for i in range(count):
        x = round(640 + (i - (count-1)/2) * pitch)
        if i == step:
            draw.rounded_rectangle((x-58, 416, x+58, 496), 22, MINT)
        _text(draw, x, 456, start+i, 46 if i == step else 34,
              '#082538' if i == step else WHITE if i < step else MUTED)


@lru_cache(maxsize=128)
def _trace(digits):
    values, _ = trace_ops.solve('bits', [digits])
    return ('0', *values)


def _prefix(draw, digits, p):
    trace = _trace(digits)
    cursor = min(p / .9, 1) * len(digits)
    step = min(int(cursor), len(digits)-1)
    phase = cursor - step
    adding = phase >= .5
    items = []
    for i, bit in enumerate(digits):
        done = i < step or (i == step and adding)
        items.append((bit, trace[2*i+2] if done else '·', done))
    _cards(draw, items, step, lambda i: _ease(phase*4) if i == step else 0)
    before, doubled, after = trace[2*step:2*step+3]
    _text(draw, 370, 456, f'{before} × 2 = {doubled}', 48, MUTED if adding else GOLD, 440)
    if adding:
        draw.line((608, 456, 668, 456), MINT, 4)
        draw.polygon([(658, 446), (672, 456), (658, 466)], MINT)
        y = 456 + 12 * (1 - _ease((phase-.5)*5))
        _text(draw, 910, y, f'{doubled} + {digits[step]} = {after}', 48, MINT, 440)


def _powers(draw, n, p):
    cursor = p * n / .78
    shown = min(n, int(cursor)+1)
    items = [('2' + SUPERSCRIPT[i], 1 << i, i < shown) for i in reversed(range(n))]
    _cards(draw, items, n-1-int(cursor), lambda i: _ease(cursor - (n-1-i)))
    power = '2' + SUPERSCRIPT[shown]
    _text(draw, 358, 456, f'{power} = {1 << shown} patterns', 43, MINT, 520, 'regular')
    draw.line((640, 427, 640, 485), LINE, 2)
    _text(draw, 922, 456, f'Max = {power} − 1 = {(1 << shown)-1}', 43, GOLD, 520, 'regular')


_RENDER = {'bits': _bits, 'count': _count, 'prefix': _prefix, 'powers': _powers}


def frame(scene, progress, index, total):
    """Render one RGB frame; rows 616 onward belong to the compositor."""
    image = _background().copy()
    draw = ImageDraw.Draw(image)
    for i, height in enumerate((12, 23, 32)):
        x = 76 + 11*i
        draw.rounded_rectangle((x, 62-height, x+6, 62), 3, MINT)
    _text(draw, 124, 47, scene['chapter'], 25, MINT, 570, left=True)
    draw.rounded_rectangle((734, 44, 1044, 50), 3, LINE)
    end = 734 + round(310 * (index + progress) / total)
    if end > 734:
        draw.rounded_rectangle((734, 44, end, 50), 3, MINT)
    _text(draw, 1134, 47, f'{index+1:02} / {total:02}', 23, MUTED, 140, 'mono')
    _text(draw, 76, 117, scene['headline'], 56, left=True)
    _RENDER[scene['kind']](draw, scene['data'], progress)
    _text(draw, 640, 574, scene['takeaway'], 33, WHITE, 1120, 'regular')
    return image
