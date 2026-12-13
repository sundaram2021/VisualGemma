# V6 visuals renderer
"""Seekable lesson diagrams. Motion changes emphasis, never the data."""
from math import cos, pi, sin

from PIL import Image, ImageDraw

from binary_visual import _ease, _text


INK = '#172d49'
TEAL = '#007970'
MINT = '#dcf6ef'
BLUE = '#405ac5'
RULE = '#d4e1ea'
PAPER = '#f3f7fb'
WHITE = '#ffffff'
AMBER = '#eb8534'
COLORS = dict(red='#ea4754', gold='#e5a123', green='#19ad78', white=WHITE,
              blue='#4678eb', orange='#fb7628', purple='#9556d9', yellow='#ffe641')


def _pulse(p, i, count):
    # One smooth pass, with a short hold on the complete diagram.
    return _ease(1 - abs((count + 1) * p - i - .75))


def _circle(d, x, y, r, fill, edge=None, width=1):
    d.ellipse((x-r, y-r, x+r, y+r), fill, edge, width)


def _tiles(d, values, p, kind):
    n = len(values)
    cols = n if n <= 5 else (n+1)//2
    pitch = min(370, 1100//cols)
    half = (pitch-48)//2
    for i, value in enumerate(values):
        row, col = divmod(i, cols)
        reverse = row and kind == 'chain'
        if reverse:
            col = cols-1-col
        x = round(640 + (col-(cols-1)/2)*pitch)
        y = 337 if n <= 5 else 253+168*row
        lift = round(10*_pulse(p, i, n))
        if kind == 'dots':
            r = 57 if n > 5 else 78
            _circle(d, x, y-lift, r+5, PAPER, RULE, 2)
            _circle(d, x, y-lift, r, COLORS[value], '#8fa5b9' if value == 'white' else None, 2)
            continue
        if kind == 'chain' and i:
            if i == cols:
                d.line((x, 316, x, 348), TEAL, 4)
                d.polygon([(x-9, 340), (x+9, 340), (x, 353)], TEAL)
            else:
                sign = -1 if reverse else 1
                a = x-sign*(half+8)
                d.line((a-sign*32, y, a, y), TEAL, 4)
                d.polygon([(a-sign*12, y-9), (a, y), (a-sign*12, y+9)], TEAL)
        h = 52 if n > 5 else 81
        y -= lift
        box = (x-half, y-h, x+half, y+h)
        d.rounded_rectangle((x-half, y-h+5, x+half, y+h+5), 18, RULE)
        d.rounded_rectangle(box, 18, MINT if lift else PAPER, TEAL if lift else RULE, 2)
        d.rounded_rectangle((x-18, y-h+13, x+18, y-h+18), 2, TEAL if lift else BLUE)
        _text(d, x, y+5, value, 43, INK, 2*half-20)


def _bars(d, values, p):
    peak = max(values) or 1
    pitch = min(220, 1060//len(values))
    w = pitch//3
    for y in range(230, 471, 60):
        d.line((101, y, 1179, y), RULE, 2 if y == 470 else 1)
    for i, value in enumerate(values):
        x = round(640 + (i-(len(values)-1)/2)*pitch)
        top = 470-round(240*(value/peak))
        lift = round(9*_pulse(p, i, len(values)))
        if top < 470:
            d.rectangle((x-w, top, x+w, 469), TEAL if lift else BLUE)
        _text(d, x, top-24-lift, value, 30, TEAL if lift else INK, pitch-10)


def _equation(d, lines, p):
    for i, line in enumerate(lines):
        y = 336 if len(lines) == 1 else 259+154*i
        lift = round(8*_pulse(p, i, len(lines)))
        last = i == len(lines)-1
        d.rounded_rectangle((96, y-60-lift, 1184, y+60-lift), 20, MINT if last else PAPER)
        _text(d, 640, y-lift, line, 64, TEAL if last else INK, 1030, 'mono')


def _fraction(d, values, p):
    n, den = values
    _text(d, 207, 283, n, 64, TEAL, 130)
    d.line((141, 337, 273, 337), INK, 5)
    _text(d, 207, 391, den, 64, INK, 130)
    if not den:
        _text(d, 757, 337, 'Undefined', 48, INK)
        return
    for i in range(den):
        left = 344+round(820*i/den)
        right = 344+round(820*(i+1)/den)-5
        d.rounded_rectangle((left, 273, right, 401), 8, TEAL if i < n else '#e1eaf2')
        lift = round(14*_pulse(p, i, den))
        if lift:
            d.rounded_rectangle((left, 412, right, 412+lift), 4, AMBER)


def _graph(d, values, p):
    edges, path = values
    nodes = list(dict.fromkeys(v for edge in edges for v in edge[:2]))
    route = [frozenset(pair) for pair in zip(path, path[1:])]
    positions = {}
    for i, v in enumerate(nodes):
        angle = pi + 2*pi*i/len(nodes)
        positions[v] = (411+round(287*cos(angle)), 334+round(127*sin(angle)))

    # A separate weight key remains readable even for non-planar graphs.
    columns = 1 if len(edges) <= 6 else 2
    rows = (len(edges)+columns-1)//columns
    for active in (False, True):
        for i, (u, v, weight) in enumerate(edges):
            pair = frozenset((u, v))
            if (pair in route) != active:
                continue
            color = TEAL if active else '#9daec4'
            d.line([positions[u], positions[v]], color, 7 if active else 3)
            x = 786 + (i//rows)*199
            y = 334 + round((i%rows-(rows-1)/2)*51)
            width = 390 if columns == 1 else 191
            d.rounded_rectangle((x, y-22, x+width, y+22), 10, MINT if active else PAPER)
            _text(d, x+width*.28, y, f'{u}–{v}', 21, INK, width*.50)
            _text(d, x+width*.77, y, weight, 23, TEAL if active else BLUE, width*.39)
    for v, (x, y) in positions.items():
        order = path or nodes
        pulse = max((_pulse(p, i, len(order)) for i, name in enumerate(order) if name == v), default=0)
        _circle(d, x, y, 35+round(8*pulse), MINT if pulse else WHITE)
        _circle(d, x, y, 31, TEAL if v in path else INK)
        _text(d, x, y, v, 25, WHITE, 51)


def _plot(d, values, p):
    m, b, *points = values
    xs, ys = zip(*points)
    lo, hi = min(xs)-.5, max(xs)+.5
    levels = (*ys, m*lo+b, m*hi+b)
    low, high = min(levels), max(levels)

    def px(x):
        return 108+round(746*(x-lo)/(hi-lo))

    def py(y):
        return 334 if high == low else 468-round(268*((y-low)/(high-low)))

    for x in range(108, 855, 74):
        d.line((x, 190, x, 478), RULE)
    for y in range(190, 479, 48):
        d.line((108, y, 854, y), RULE)
    if lo <= 0 <= hi:
        d.line((px(0), 190, px(0), 478), '#a2b4c9', 2)
    if low <= 0 <= high:
        d.line((108, py(0), 854, py(0)), '#a2b4c9', 2)
    d.line((108, py(m*lo+b), 854, py(m*hi+b)), BLUE, 5)
    for x, y in points:
        d.line((px(x), py(y), px(x), py(m*x+b)), AMBER, 4)
    # Keep coordinates off the plot: observations can coincide exactly.
    for i, (x, y) in enumerate(points):
        focus = _pulse(p, i, len(points))
        row = 334+round((i-(len(points)-1)/2)*40)
        if focus:
            d.rounded_rectangle((888, row-18, 1184, row+18), 10, MINT)
        _text(d, 1036, row, f'({x}, {y})', 23, TEAL if focus else INK, 278, 'mono')
        _circle(d, px(x), py(y), 9+round(4*focus), TEAL, WHITE, 2)


def _orbits(d, values, p):
    """Top-down solar system: values=[[name, radius_fraction, size, color, speed], ...]."""
    from lantern_art import star
    cx, cy = 640, 334
    star(d, cx, cy, 34)
    _circle(d, cx, cy, 30, '#ffd23e')
    shown = values
    for i, (name, frac, size, color, speed) in enumerate(shown):
        rx, ry = 500 * frac, 190 * frac
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline='#9daec4', width=2)
        ang = 2 * pi * (speed * p + i * 0.37)
        x, y = cx + rx * cos(ang), cy + ry * sin(ang)
        _circle(d, x, y, max(7, round(size)), color)
        lx = max(120, min(1160, x))
        _text(d, lx, y - size - 22, name, 23, INK, 170)


def _code(d, lines, p):
    """Editor panel: code lines reveal progressively; final line highlighted."""
    import re as _re
    d.rounded_rectangle((108, 190, 1172, 498), 22, '#0d1b2e')
    d.rounded_rectangle((108, 190, 1172, 236), 22, '#16324a')
    for i, c in enumerate(('#ff6b4a', '#ffc353', '#38d39f')):
        _circle(d, 150 + i * 38, 213, 10, c)
    _text(d, 790, 213, 'app.py', 24, '#9fb8cc', 300, 'mono')
    shown = max(1, int(round(p * len(lines))))
    keywords = ('from', 'import', 'def', 'return', 'class', 'if', 'else', 'for', 'in', 'with', 'as', 'raise', 'app', 'route')
    for i, line in enumerate(lines[:shown]):
        y = 272 + i * 38
        if i == len(lines) - 1 and p > .6:
            d.rounded_rectangle((128, y - 24, 1152, y + 24), 10, '#1d4a3a')
        color = '#ffc353' if line.lstrip().startswith('@') else '#e8eef4'
        _text(d, 150, y, line if line else ' ', 27, color, 990, 'mono', left=True)


_RENDER = dict(bars=_bars, fraction=_fraction, equation=_equation, graph=_graph, plot=_plot, orbits=_orbits, code=_code)


def frame(scene, progress, index, total):
    """Render a zero-indexed lesson_media scene at normalized progress."""
    p = min(1, max(0, progress))
    image = Image.new('RGB', (1280, 720), '#060d1c')
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, 1279, 615), PAPER)
    d.rounded_rectangle((64, 27, 72, 55), 4, TEAL)
    _text(d, 90, 41, scene['chapter'], 24, TEAL, 620, left=True)
    d.rounded_rectangle((766, 38, 1046, 44), 3, RULE)
    end = 766+round(280*(index+p)/total)
    if end > 766:
        d.rounded_rectangle((766, 38, end, 44), 3, TEAL)
    _text(d, 1140, 41, f'{index+1:02} / {total:02}', 22, INK, 146, 'mono')
    _text(d, 64, 103, scene['headline'], 53, INK, 1152, left=True)
    d.rounded_rectangle((60, 157, 1220, 521), 28, '#e3ebf3')
    d.rounded_rectangle((60, 151, 1220, 515), 28, WHITE, RULE)
    kind, values = scene['kind'], scene['data']
    if kind in ('cards', 'chain', 'dots'):
        _tiles(d, values, p, kind)
    else:
        _RENDER[kind](d, values, p)
    _text(d, 640, 569, scene['takeaway'], 33, TEAL, 1140)
    return image
