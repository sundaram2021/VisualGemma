# V5 charts renderer
"""Seekable shopping discount frames."""
from functools import lru_cache

from PIL import Image, ImageDraw

from binary_visual import _ease, _font, _text


INK = '#251c39'
PAPER = '#fff9ec'
PEACH = '#ffad89'
LIME = '#dbf787'
TEAL = '#00756b'
BERRY = '#aa3656'
TRACK = '#e7e1db'


@lru_cache(maxsize=1)
def _background():
    image = Image.new('RGB', (1280, 720), INK)
    draw = ImageDraw.Draw(image)
    # Price tag and punched coupon edges.
    draw.polygon([(76, 31), (99, 31), (115, 47), (99, 63), (76, 63)], LIME)
    draw.ellipse((83, 43, 91, 51), INK)
    draw.rounded_rectangle((76, 174, 1204, 514), 28, PAPER)
    for x in (76, 1204):
        draw.ellipse((x-17, 327, x+17, 361), INK)
    for x in range(84, 1200, 20):
        draw.line((x, 535, x+9, 535), '#675674', 2)
    return image


@lru_cache(maxsize=128)
def _lines(label, size, width):
    font = _font('bold', size)
    if font.getlength(label) <= width or ' ' not in label:
        return (label,)
    # Balance the lines before fitting each to the available width.
    split = min((i for i, c in enumerate(label) if c == ' '),
                key=lambda i: max(font.getlength(label[:i]), font.getlength(label[i+1:])))
    return label[:split], label[split+1:]


def _label(draw, x, y, label, size, width):
    lines = _lines(label.strip(), size, width)
    for i, line in enumerate(lines):
        center = y + (i - (len(lines)-1)/2) * (size+6)
        _text(draw, x, center, line, size, INK, width)


def _meter(draw, y, ratio, color):
    draw.rounded_rectangle((144, y, 1135, y+43), 12, TRACK)
    width = round(992 * ratio)
    if width:
        draw.rounded_rectangle((144, y, 143+width, y+43), min(12, width//2), color)


def _bar(draw, data, p):
    whole, part, label = data
    ratio = part / whole
    _label(draw, 640, 234, label, 32, 992)
    _text(draw, 405, 333, f'{part} / {whole}', 68, INK, 380)
    exact = (10000 * part) % whole == 0
    percent = f'{100*ratio:.2f}'.rstrip('0').rstrip('.')
    _text(draw, 640, 333, '=' if exact else '≈', 54, INK)
    _text(draw, 875, 333, percent + '%', 75, TEAL, 380)
    _meter(draw, 401, ratio * _ease(p/.75), TEAL)
    for i in range(1, 10):
        x = round(144 + 992*i/10)
        draw.line((x, 401, x, 444), PAPER, 2)
    _text(draw, 144, 474, '0%', 22, INK)
    _text(draw, 1136, 474, '100%', 22, INK)


def _grid(draw, data, p):
    percent, label = data
    filled = round(percent * _ease(p/.30))
    for i in range(100):
        x = 184 + 30*(i % 10)
        y = 196 + 30*(i // 10)
        draw.rounded_rectangle((x, y, x+25, y+25), 5, TEAL if i < filled else TRACK)
    for y in range(205, 490, 16):
        draw.line((585, y, 585, y+7), '#c8bfb9', 2)
    _label(draw, 881, 250, label, 32, 526)
    _text(draw, 881, 361, f'{percent}%', 110, TEAL, 520)
    _text(draw, 881, 456, f'{percent} / 100', 32, INK, 520, 'mono')


def _math(draw, equations, p):
    count = len(equations)
    for i, equation in enumerate(equations):
        phase = p * count / .9 - i
        if phase < 0:
            break
        y = round(344 + (i - (count-1)/2)*100 + 16*(1-_ease(phase*2)))
        final = i == count-1
        if final:
            draw.rounded_rectangle((124, y-43, 1156, y+43), 18, LIME)
        draw.ellipse((150, y-23, 196, y+23), INK if final else BERRY)
        _text(draw, 173, y, i+1, 24, PAPER)
        _text(draw, 660, y, equation, 58 if final else 46, INK, 878)


def _compare(draw, items, p):
    scale = max(value for _, value in items) or 1
    for i, (label, value) in enumerate(items):
        y = 232 + 156*i
        color = (BERRY, TEAL)[i]
        _label(draw, 519, y, label, 30, 750)
        _text(draw, 1030, y, value, 48, color, 210)
        _meter(draw, y+47, value/scale * _ease((p-.1*i)/.68), color)


_RENDER = {'bar': _bar, 'grid': _grid, 'math': _math, 'compare': _compare}


def frame(scene, progress, index, total):
    """Render one RGB frame; rows 616 onward belong to the compositor."""
    image = _background().copy()
    draw = ImageDraw.Draw(image)
    _text(draw, 130, 47, scene['chapter'], 25, LIME, 560, left=True)
    draw.rounded_rectangle((734, 44, 1044, 50), 3, '#675674')
    end = 734 + round(310 * (index + progress) / total)
    if end > 734:
        draw.rounded_rectangle((734, 44, end, 50), 3, PEACH)
    _text(draw, 1134, 47, f'{index+1:02} / {total:02}', 23, PEACH, 140, 'mono')
    _text(draw, 76, 117, scene['headline'], 56, PAPER, 1120, left=True)
    _RENDER[scene['kind']](draw, scene['data'], progress)
    _text(draw, 640, 574, scene['takeaway'], 33, PAPER, 1120, 'regular')
    return image
