# VisualGemma algebra lessons
"""Three-stage algebra diagrams. Only the emitted snippets need Manim."""

import re


def _text(value, x, y, color='WHITE', size=30):
    return (f'Text({str(value)!r}, font_size={size}, color={color})'
            f'.move_to([{x}, {y}, 0])')


def _line(x, y, u, v, color='BLUE'):
    return f'Line([{x}, {y}, 0], [{u}, {v}, 0], color={color})'


def _beat(instruction, speech, *objects):
    group = 'VGroup(' + ', '.join(objects) + ')'
    return instruction, speech, f'self.play(FadeIn({group}), run_time=1)'


def _row(family, title, prompt, answer, first, second, conclusion, result):
    last = _beat(f'Highlight {result} below the diagram.', conclusion,
                 _text(result, 0, -2.45, 'YELLOW', 38))
    return dict(family=family, title=title, prompt=prompt,
                answer=str(answer), beats=[first, second, last])


def _linear(i):
    a, b, x = 2 + i % 4, 3 + i, 8 + i
    total = a*x + b
    equation = f'{a}x + {b} = {total}'
    request = ('Solve for x in', 'Find x given', 'Isolate x in',
               'Determine the value of x in')[i % 4]
    tiles = []
    for j in range(a + 1):
        p = (j - a/2)*1.5
        color = 'BLUE' if j < a else 'ORANGE'
        tiles.extend([f'Square(side_length=1.3, color={color}).move_to([{p}, .6, 0])',
                      _text('x' if j < a else b, p, .6, color)])
    return _row('linear-equation', 'Undo two operations', f'{request} {equation}.', x,
        _beat('Show equal unknown tiles and one orange constant.',
              f'These {a} blue tiles represent equal unknown amounts.',
              _text(equation, 0, 2), *tiles),
        _beat('Subtract the orange amount from both sides.',
              f'Remove {b} from both sides to leave {a*x}.',
              _text(f'{a}x = {total} - {b} = {a*x}', 0, -.95, 'GREEN')),
        f'Divide by {a} to get {x} per tile.', f'x = {x}')


def _distance(i):
    center, radius = 12 + 3*i, 4 + i % 5
    right = center + radius
    equation = f'|x - {center}| = {radius}'
    request = ('Find the larger solution of', 'Give the greater root of',
               'Identify the rightmost solution of', 'Solve for the larger x in')[i % 4]
    return _row('absolute-distance', 'Two points, one distance',
        f'{request} {equation}.', right,
        _beat('Mark the center on a horizontal number line.',
              f'Absolute value measures distance from the center, {center}.',
              _text(equation, 0, 2.1), _line(-5, .3, 5, .3),
              'Dot([0, .3, 0])', _text(center, 0, -.3)),
        _beat('Draw equal jumps left and right, emphasizing the right.',
              f'Both solutions lie {radius} units from that center.',
              *(f'Arrow([0, .3, 0], [{4*s}, .3, 0], buff=0, color={c})'
                for s, c in [(-1, 'GREY'), (1, 'GREEN')]),
              _text(f'-{radius}', -2, .95), _text(f'+{radius}', 2, .95, 'GREEN'),
              _text(center-radius, -4, -.3), _text('?', 4, -.3, 'GREEN'),
              _text(f'{center} + {radius}', 0, -1.25, 'GREEN')),
        f'Moving right gives the larger solution, {right}.', f'x = {right}')


def _powers(i):
    base, a, b = 2 + i % 4, 3 + i//2, 6 + (i+1)//2
    n = a + b
    product = f'{base}^{a} * {base}^{b}'
    request = ('Find the exponent', 'Give the resulting exponent',
               'Determine the new exponent', 'What exponent do you get')[i % 4]
    prompt = f'{request} when writing {product} as one power of {base}'
    return _row('power-product', 'Count repeated factors',
        prompt + ('?' if i % 4 == 3 else '.'), n,
        _beat('Label two rows of dots by their powers.',
              f'Each dot stands for one factor of {base}.',
              *(_text(f'{base}^{count}', -4, y, color)
                for count, y, color in [(a, 2, 'BLUE'), (b, 1, 'GREEN')]),
              *(f'Dot([{.48*j - 2.5:.2f}, {y}, 0], radius=.12, color={color})'
                for count, y, color in [(a, 2, 'BLUE'), (b, 1, 'GREEN')]
                for j in range(count))),
        _beat('Merge both counts into a single exponent.',
              f'Multiplication combines {a} blue factors with {b} green factors.',
              _line(-2, .55, 0, -.35), _line(2, .55, 0, -.35, 'GREEN'),
              _text(f'{base}^({a} + {b})', 0, -1)),
        f'The combined factor count makes the exponent {n}.', f'Exponent = {n}')


def _sequence(i):
    start, step, index = 5 + i, 2 + i % 4, 7 + i//4
    target = start + (index-1)*step
    terms = [start + j*step for j in range(3)]
    request = ('Find', 'Calculate', 'Predict', 'Work out')[i % 4]
    prompt = (f'{request} term {index} of the arithmetic sequence starting '
              f'with {terms[0]}, {terms[1]}, {terms[2]}.')
    stairs = []
    for j, term in enumerate(terms):
        x, y = -4 + 3*j, .3 + .65*j
        stairs.extend([_line(x-1, y, x+1, y), _text(term, x, y+.45)])
        if j:
            stairs.extend([_line(x-2, y-.65, x-1, y, 'GREEN'),
                           _text(f'+{step}', x-1.5, y+.35, 'GREEN', 23)])
    return _row('arithmetic-sequence', 'Count the jumps', prompt, target,
        _beat('Build three rising steps with equal increases.',
              f'Each new term adds {step} to the previous term.', *stairs),
        _beat('Show the starting term plus all required jumps.',
              f'Reaching term {index} takes {index-1} jumps from the start.',
              _text(f'{start} + {index-1} × {step}', 0, -1, 'GREEN')),
        f'Adding those jumps gives {target} for term {index}.', f'Term {index} = {target}')


def _minimum(i):
    h, k = 3 + i % 4, 10 + i
    c = h*h + k
    expr = f'x^2 - {2*h}x + {c}'
    request = ('Find the minimum value of', 'Calculate the smallest value of',
               'Determine the minimum of', 'Give the least possible value of')[i % 4]
    return _row('quadratic-minimum', 'Complete the square',
        f'{request} {expr} for real x.', k,
        _beat('Sketch the upward parabola beneath its expression.',
              'This upward opening parabola has one lowest point.',
              _text(expr, 0, 2.25),
              'ParametricFunction(lambda t: [t, .25*t*t-.65, 0], t_range=[-3, 3], color=BLUE)'),
        _beat('Mark the vertex and rewrite using a square.',
              f'The squared part vanishes when x equals {h}.',
              'Dot([0, -.65, 0], color=GREEN)', _text(f'x = {h}', 0, .35, 'GREEN'),
              _text(f'(x - {h})^2 + {c} - {h*h}', 0, -1.45)),
        f'The square cannot go negative, so the minimum is {k}.',
        f'Minimum = {k}')


def _slope(i):
    x, y, run, m = 1 + i % 4, 4 + i, 3 + i//4, 2 + i
    u, v = x + run, y + run*m
    request = ('Find the slope', 'Calculate the gradient', 'Determine the slope',
               'Work out the gradient')[i % 4]
    prompt = f'{request} of the line through ({x}, {y}) and ({u}, {v}).'
    return _row('line-slope', 'Rise over run', prompt, m,
        _beat('Connect the two labeled points in a schematic.',
              'Read the coordinates from left to right.',
              _line(-3, -.5, 3, 1.7), 'Dot([-3, -.5, 0])', 'Dot([3, 1.7, 0])',
              _text(f'({x}, {y})', -3.7, .2), _text(f'({u}, {v})', 3, 2.3)),
        _beat('Complete the triangle with horizontal and vertical changes.',
              f'The line rises {v-y} units over {run} horizontal units.',
              _line(-3, -.5, 3, -.5, 'GREEN'), _line(3, -.5, 3, 1.7, 'ORANGE'),
              _text(f'{u} - {x} = {run}', 0, -1.15, 'GREEN'),
              _text(f'{v} - {y} = {v-y}', 4.65, .6, 'ORANGE', 23)),
        f'Dividing rise by run gives a slope of {m}.', f'{v-y} / {run} = {m}')


def lessons():
    for build in (_linear, _distance, _powers, _sequence, _minimum, _slope):
        for i in range(16):
            yield build(i)


def _solve(family, prompt):
    """Use the stated inputs, never the generator index or displayed work."""
    nums = list(map(int, re.findall(r'\d+', prompt)))
    if family == 'linear-equation':
        a, b, total = nums
        return next(x for x in range(total+1) if a*x+b == total)
    if family == 'absolute-distance':
        c, r = nums
        return max(x for x in range(2*max(nums)+1) if abs(x-c) == r)
    if family == 'power-product':
        p, a, q, b, base = nums
        if not p == q == base or base < 2:
            raise ValueError
        value, count = p**a * q**b, 0
        while value > 1:
            value //= base
            count += 1
        return count
    if family == 'arithmetic-sequence':
        index, a, b, c = nums
        if b-a != c-b:
            raise ValueError
        for _ in range(3, index):
            b, c = c, 2*c-b
        return c
    if family == 'quadratic-minimum':
        degree, b, c = nums
        if degree != 2 or b % 2:
            raise ValueError
        # Even linear coefficient puts the real minimum on the integer grid.
        return min(x*x-b*x+c for x in range(b+1))
    if family == 'line-slope':
        x, y, u, v = nums
        # Search for a slope producing identical intercepts.
        return next(m for m in range(v+1) if y-m*x == v-m*u)
    raise ValueError


def verify(row):
    try:
        expected = str(_solve(row['family'], row['prompt']))
        beats = row['beats']
        if row['answer'] != expected or not isinstance(beats, list) or len(beats) != 3:
            return False
        for beat in beats:
            if not isinstance(beat, tuple) or len(beat) != 3:
                return False
            if not all(isinstance(s, str) and s.strip() for s in beat):
                return False
            if not 6 <= len(beat[1].split()) <= 11:
                return False
        return bool(re.search(rf'(?<![\w.+-]){expected}(?!\w|\.\d)', beats[-1][1]))
    except (KeyError, TypeError, ValueError, StopIteration):
        return False
