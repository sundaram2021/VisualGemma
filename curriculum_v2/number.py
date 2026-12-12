# VisualGemma number lessons
"""Small arithmetic demonstrations. Manim is needed only by the renderer."""

import math
import re


def _text(label, y, x=0, size=30, color='WHITE'):
    return (f'Text({str(label)!r}, font_size={size}, color={color})'
            f'.move_to([{x}, {y}, 0])')


def _beat(direction, speech, *objects):
    group = 'VGroup(' + ', '.join(objects) + ')'
    return direction, speech, f'self.play(FadeIn({group}), run_time=1)'


def _row(family, title, prompt, result, first, second, conclusion, label):
    final = _beat(f'Show {label} in gold below the diagram.', conclusion,
                  _text(label, -2.65, size=38, color='GOLD'))
    return dict(family=family, title=title, prompt=prompt,
                answer=str(result), beats=[first, second, final])


def _remainders():
    requests = (
        'What remainder do you get when dividing {} by {}?',
        'Pack {} beads into bags of {}. How many stay loose?',
        'Find the remainder of {} divided by {}.',
        'Arrange {} dots in rows of {}. How many dots are left over?',
    )
    for i, (n, d) in enumerate(((17, 5), (23, 7), (26, 6), (29, 8),
                                (31, 6), (34, 9), (37, 8), (41, 9),
                                (19, 4), (22, 5), (27, 8), (32, 7),
                                (35, 6), (38, 9), (43, 8), (47, 9))):
        q, r = divmod(n, d)
        dots = [f'VGroup(*(Dot([(j%{d}-{(d-1)/2})*.65, 1.35-j//{d}*.53, 0], '
                f'radius=.15, color=BLUE) for j in range({n})))']
        frames = [f'RoundedRectangle(width={d*.65}, height=.48, corner_radius=.12, '
                  f'color=GREEN).move_to([0, {1.35-k*.53}, 0])' for k in range(q)]
        yield _row('division-remainder', 'Leftover dots', requests[i%4].format(n, d), r,
                   _beat(f'Lay out {n} dots, wrapping after {d}.',
                         f'Arrange {n} dots in rows of {d}.',
                         _text(f'{n} divided by {d}', 2.2), *dots),
                   _beat('Outline only complete rows in green.',
                         f'The {q} complete rows contain {q*d} dots altogether.', *frames),
                   f'The {r} dots outside the frames give the remainder.' if r != 1
                   else 'The single unframed dot gives a remainder of 1.',
                   f'{n} − {q*d} = {r}')


def _cuts():
    requests = (
        'Find the greatest common divisor of {} and {}.',
        'Ribbons measure {} and {} cm. What longest equal cut length leaves no waste?',
        'What is the largest whole number dividing both {} and {}?',
        'Which greatest common factor do {} and {} share?',
    )
    for i, (a, b) in enumerate(((8, 12), (10, 15), (12, 20), (14, 21),
                                (15, 24), (16, 28), (18, 30), (20, 35),
                                (21, 27), (24, 32), (25, 40), (28, 42),
                                (30, 48), (32, 56), (36, 45), (40, 60))):
        g = math.gcd(a, b)
        bars, cuts = [], []
        for length, y in ((a, 1.55), (b, -.1)):
            width = 9*length/b
            bars.extend([_text(length, y, -5.35),
                         f'Rectangle(width={width}, height=.8, color=BLUE, fill_opacity=.35)'
                         f'.move_to([{-4.5+width/2}, {y}, 0])'])
            for j in range(g, length, g):
                x = -4.5+9*j/b
                cuts.append(f'Line([{x},{y-.4},0], [{x},{y+.4},0], color=YELLOW)')
        yield _row('greatest-common-divisor', 'Longest equal cuts', requests[i%4].format(a, b), g,
                   _beat('Align two scaled strips at their left edges.',
                         f'These strips measure {a} and {b} units.', *bars),
                   _beat('Mark equal sections and show the reduced ratio.',
                         f'The ratio {a//g} to {b//g} cannot be reduced further.',
                         *cuts, _text(f'{a} : {b}  →  {a//g} : {b//g}', -1.45)),
                   f'So the longest possible piece measures {g} units.',
                   f'{a} ÷ {a//g} = {b} ÷ {b//g} = {g}')


def _stairs():
    requests = (
        'Add the integers from 1 through {} inclusive.',
        'What is the sum of the first {} positive integers?',
        'A staircase has {} rows, starting with one tile and growing by one per row. How many tiles?',
        'Find the triangular number at position {}.',
    )
    for i, n in enumerate(range(3, 19)):
        total = n*(n+1)//2
        side = min(.62, 3.35/n)
        def cells(start, stop, color):
            return (f'VGroup(*[Square(side_length={side}, stroke_width=1, color={color}, '
                    f'fill_opacity=.7).move_to([(c-{n/2})*{side}, .35+({(n-1)/2}-r)*{side}, 0]) '
                    f'for r in range({n}) for c in range({start}, {stop})])')
        yield _row('triangular-sum', 'Double the staircase', requests[i%4].format(n), total,
                   _beat('Build blue steps, adding one tile per row.',
                         f'The rows grow from one tile to {n}.',
                         cells('0', 'r+1', 'BLUE'), _text(f'{n} rows', .35, -4.5)),
                   _beat('Fill the rectangle with a rotated green copy.',
                         f'A second staircase makes each row {n+1} tiles wide.',
                         cells('r+1', n+1, 'GREEN'), _text(f'{n+1} columns', 2.4, size=24)),
                   f'Half the rectangle gives {total} tiles in one staircase.',
                   f'{n} × {n+1} ÷ 2 = {total}')


def _bits():
    requests = (
        'Convert binary {} to decimal.', 'What decimal value does binary {} represent?',
        'Read {} as a binary numeral and give its decimal value.',
        'Write the binary number {} in decimal notation.',
    )
    for i, bits in enumerate(('1011', '1101', '1110', '10001', '10101', '10110',
                              '11001', '11011', '11101', '100011', '100101', '101010',
                              '101111', '110010', '111001', '111110')):
        cards, weights, selected = [], [], []
        for j, bit in enumerate(bits):
            x = (j-(len(bits)-1)/2)*1.7
            value = 2**(len(bits)-1-j)
            cards.extend([f'Rectangle(width=1.4, height=1.25, color=BLUE).move_to([{x},1.4,0])',
                          _text(bit, 1.4, x, 36)])
            weights.append(_text(value, .1, x, 30, 'GREEN' if bit == '1' else 'GRAY'))
            if bit == '1':
                selected.append(value)
        total = sum(selected)
        yield _row('binary-conversion', 'Binary place values', requests[i%4].format(bits), total,
                   _beat('Put each binary digit in its own card.',
                         'Read the cards from right to left.', *cards),
                   _beat('Double weights leftward and highlight active places.',
                         'Start at one and double each successive place value.',
                         *weights, _text(' + '.join(map(str, selected)), -1.2, color='GREEN')),
                   f'Adding the green values gives {total} in decimal.', f'Decimal: {total}')


def _squares():
    requests = (
        'Subtract the square of {} from the square of {}.',
        'A square of side {} is cut from a square of side {}. What area remains?',
        'How much smaller is {} squared than {} squared?',
        'Find the positive difference between the squares of {} and {}.',
    )
    for i, (a, b) in enumerate(((2, 5), (3, 7), (4, 6), (5, 8), (3, 9), (6, 10),
                                (7, 11), (5, 12), (8, 13), (9, 14), (6, 15), (11, 16),
                                (10, 17), (7, 18), (12, 19), (15, 20))):
        result = b*b-a*a
        s = 3.6*a/b
        yield _row('square-difference', 'Square cutout', requests[i%4].format(a, b), result,
                   _beat('Shade the whole square blue and label its area.',
                         f'The outer square has side length {b}.',
                         'Square(side_length=3.6, color=BLUE, fill_opacity=.6).move_to([-2,.35,0])',
                         _text(f'{b} × {b} = {b*b}', 1.2, 2.7)),
                   _beat('Mask the upper right corner and label its area.',
                         f'Remove the corner square with side length {a}.',
                         f'Square(side_length={s}, color=RED, fill_color=BLACK, fill_opacity=1)'
                         f'.move_to([{-.2-s/2},{2.15-s/2},0])',
                         _text(f'{a} × {a} = {a*a}', -.5, 2.7, color='RED')),
                   f'The blue region covers {result} square units.', f'{b*b} − {a*a} = {result}')


def _factors():
    requests = (
        'How many positive divisors does {} have?', 'Count the positive factors of {}.',
        'How many whole numbers divide {} exactly, excluding zero?',
        'Find the number of distinct positive divisors of {}.',
    )
    for i, n in enumerate((12, 16, 18, 20, 24, 28, 30, 36, 42, 45, 48, 49, 54, 60, 64, 72)):
        pairs = [(d, n//d) for d in range(1, math.isqrt(n)+1) if n%d == 0]
        top, bottom = [], []
        for j, (d, partner) in enumerate(pairs):
            x = (j-(len(pairs)-1)/2)*1.8
            top.append(_text(d, 1.05, x, color='BLUE'))
            if d == partner:
                bottom.append(f'Circle(radius=.43, color=GOLD).move_to([{x},1.05,0])')
            else:
                bottom.extend([f'Line([{x},.6,0], [{x},-.55,0], color=GRAY)',
                               _text(partner, -1, x, color='GREEN')])
        square = pairs[-1][0] == pairs[-1][1]
        count = 2*len(pairs)-square
        yield _row('divisor-count', 'Factor partners', requests[i%4].format(n), count,
                   _beat('List divisors up to the square root in blue.',
                         f'Test divisors of {n} through its square root.',
                         _text(f'Factors of {n}', 2.2), *top),
                   _beat('Connect partners vertically and circle any self-pair.',
                         'Count the circled square root only once.' if square else
                         f'Divide {n} by each blue factor to find its partner.', *bottom),
                   f'Counting distinct factors gives {count} positive divisors.',
                   f'{count} positive divisors')


def lessons():
    for generate in (_remainders, _cuts, _stairs, _bits, _squares, _factors):
        yield from generate()


def _solve(family, prompt):
    inputs = list(map(int, re.findall(r'\d+', prompt)))
    if family == 'division-remainder':
        n, d = inputs
        return n - (n//d)*d
    if family == 'greatest-common-divisor':
        a, b = inputs
        return max(k for k in range(1, min(a, b)+1) if not (a%k or b%k))
    if family == 'triangular-sum':
        if inputs[:1] == [1] and len(inputs) == 2:
            inputs.pop(0)
        n, = inputs
        return sum(range(1, n+1))
    if family == 'binary-conversion':
        digits, = inputs
        return int(str(digits), 2)
    if family == 'square-difference':
        a, b = inputs
        return (b-a)*(b+a)
    if family == 'divisor-count':
        n, = inputs
        return sum(n%d == 0 for d in range(1, n+1))
    raise ValueError(family)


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
        return re.findall(r'\b\d+\b', beats[-1][1]) == [expected]
    except (KeyError, ValueError, TypeError, ArithmeticError):
        return False
