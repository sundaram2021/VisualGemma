# VisualGemma calculus lessons
"""Deterministic calculus mini-lessons. Manim runs only in the host scene."""

import re


_REQUESTS = (
    'Find {question}.', 'What is {question}?',
    'Show me how to calculate {question}.', 'Can you explain {question}?',
    'Work out {question}.', 'Could you illustrate {question}?',
    'Walk me through {question}.', 'How do I compute {question}?',
)

# Each question contains two integer fields in reading order.
_LESSONS = {
    'removable-limit': (
        'Approaching a Hole',
        'the limit of (x² - {}) / (x - {}) as x approaches the denominator’s zero',
        'The denominator vanishes at {1}, leaving a hole.',
        'Factor the numerator and cancel away from the hole.',
        'Both sides approach the same value, {}.',
    ),
    'tangent-slope': (
        'Slope at One Point',
        'the tangent slope of y = {}x² at x = {}',
        'Mark the point where x equals {1}.',
        'The power rule brings the exponent down as a factor.',
        'Evaluating the derivative gives a slope of {}.',
    ),
    'definite-integral': (
        'Area Under a Line',
        'the integral of 2x + {} from zero to {}',
        'The height starts at {} and rises steadily.',
        'Average the endpoint heights to flatten this trapezoid.',
        'Multiplying by the width gives an integral of {}.',
    ),
    'chain-rule': (
        'Two Linked Rates',
        'the derivative of ({}x + 1)² at x = {}',
        'First multiply the input by {} and add one.',
        'Double that intermediate value for the outer derivative.',
        'Multiplying both rates gives a derivative of {}.',
    ),
    'related-rates': (
        'A Growing Square',
        'the area growth rate in square meters per second when a square’s side is {} meters and growing at {} meters per second',
        'Each side currently measures {} meters in length.',
        'Two edge strips contribute equally to instantaneous growth.',
        'The area grows by {} square meters per second.',
    ),
    'geometric-series': (
        'Summing Shrinking Terms',
        'the infinite geometric sum starting at {} with ratio 1/{}',
        'The first term contributes {} to the total.',
        'Each new term divides the previous one by {1}.',
        'Dividing by one minus the ratio gives {}.',
    ),
}


def _text(label, x, y, color='WHITE'):
    return f'Text({label!r}, font_size=30, color={color}).move_to([{x}, {y}, 0])'


def _beat(instruction, speech, *objects):
    group = ', '.join(objects)
    return instruction, speech, f'self.play(FadeIn(VGroup({group})), run_time=1)'


def _row(key, index, a, b, value, first, second, result):
    title, question, intro, method, conclusion = _LESSONS[key]
    answer = str(value)
    return dict(
        family=key, title=title, answer=answer,
        prompt=_REQUESTS[index % len(_REQUESTS)].format(question=question.format(a, b)),
        beats=[
            _beat(first[0], intro.format(a, b), *first[1:]),
            _beat(second[0], method.format(a, b), *second[1:]),
            _beat('Reveal ' + result, conclusion.format(answer), _text(result, 0, -2.75, 'GREEN')),
        ],
    )


def lessons():
    for i in range(16):
        n = i + 2
        yield _row('removable-limit', i, n*n, n, 2*n,
            ('Draw the punctured line with an open center.',
             _text(f'(x² - {n*n}) / (x - {n})', 0, 2.2),
             'Line([-4,-1.4,0],[-.16,-.056,0],color=BLUE)',
             'Line([.16,.056,0],[4,1.4,0],color=BLUE)',
             'Circle(radius=.17,color=YELLOW)', _text(f'x = {n}', 0, -.65)),
            ('Point inward along both branches and show the cancellation.',
             'Arrow([-3,-1.05,0],[-.4,-.14,0],buff=0,color=YELLOW)',
             'Arrow([3,1.05,0],[.4,.14,0],buff=0,color=YELLOW)',
             _text(f'(x + {n})(x - {n}) / (x - {n}) = x + {n}', 0, -1.95)),
            f'Limit = {n} + {n} = {2*n}')

        a, x = 2 + i % 4, 3 + i // 4
        slope = 2*a*x
        # Plot y = a*t² with horizontal unit .7 and vertical unit 3/(100*a).
        px, py = .7*x - 3.5, .03*x*x - 1.4
        yield _row('tangent-slope', i, a, x, slope,
            ('Mark the selected point on the parabola.',
             _text(f'y = {a}x²    at x = {x}', 0, 2.25),
             'ParametricFunction(lambda t: [.7*t-3.5,.03*t*t-1.4,0], t_range=[0,10], color=BLUE)',
             f'Dot([{px},{py},0],color=YELLOW)'),
            ('Overlay the tangent and write the derivative.',
             f'Line([{px-1.4},{py-.12*x},0],[{px+1.4},{py+.12*x},0],color=YELLOW)',
             _text(f'dy/dx = 2 × {a} × x', 0, -2)),
            f'Slope = {2*a} × {x} = {slope}')

        h, w = 3 + i // 4, 2 + i % 4
        area = w*(h+w)
        left, right = h*.2-1.5, (h+2*w)*.2-1.5
        yield _row('definite-integral', i, h, w, area,
            ('Shade the trapezoid and label its parallel sides.',
             _text(f'y = 2x + {h}     width = {w}', 0, 2.3),
             f'Polygon([{-w/2},-1.5,0],[{w/2},-1.5,0],[{w/2},{right},0],[{-w/2},{left},0],color=BLUE,fill_opacity=.35)',
             _text(str(h), -w/2-.55, (left-1.5)/2),
             _text(str(h+2*w), w/2+.55, (right-1.5)/2)),
            ('Outline an equal-area rectangle at the mean height.',
             f'Rectangle(width={w},height={(h+w)*.2},color=YELLOW).move_to([0,{(h+w)*.1-1.5},0])',
             _text(f'Mean height = ({h} + {h+2*w}) / 2 = {h+w}', 0, -2)),
            f'Integral = {w} × {h+w} = {area}')

        u = a*x + 1
        rate = 2*u*a
        yield _row('chain-rule', i, a, x, rate,
            ('Connect the input, inner value and squared output.',
             *[f'Circle(radius=.78,color=BLUE).shift({p}*RIGHT)' for p in (-4, 0, 4)],
             _text(str(x), -4, 0), _text(str(u), 0, 0), _text(str(u*u), 4, 0),
             'Arrow(3.2*LEFT,.8*LEFT,buff=.06)', 'Arrow(.8*RIGHT,3.2*RIGHT,buff=.06)',
             _text(f'u = {a}x + 1', -2, 1.4), _text('y = u²', 2, 1.4)),
            ('Label each arrow with its local derivative.',
             _text(f'du/dx = {a}', -2, -1.3, 'YELLOW'),
             _text(f'dy/du = 2 × {u}', 2, -1.3, 'YELLOW')),
            f'dy/dx = {2*u} × {a} = {rate}')

        side, speed = 5 + i % 4, 2 + i // 4
        length, strip = side*.37, speed*.08
        edge = (length+strip)/2
        growth = 2*side*speed
        yield _row('related-rates', i, side, speed, growth,
            ('Label the original square with its side length.',
             f'Square(side_length={length},color=BLUE)', _text(f'{side} m', 0, 0),
             _text(f'ds/dt = {speed} m/s', 0, 2.35)),
            ('Highlight the top and right strips, omitting the tiny corner.',
             f'Rectangle(width={length},height={strip},color=YELLOW,fill_opacity=.5).shift({edge}*UP)',
             f'Rectangle(width={strip},height={length},color=YELLOW,fill_opacity=.5).shift({edge}*RIGHT)',
             _text('dA/dt = 2s × ds/dt', 0, -2)),
            f'2 × {side} × {speed} = {growth} m²/s')

        d, scale = 2 + i % 4, 3 + i // 4
        term, total = (d-1)*scale, d*scale
        # The remaining length after k terms is 8/d**k.
        yield _row('geometric-series', i, term, d, total,
            ('Fill the first fraction of a total-length bar.',
             _text(f'First term = {term}     ratio = 1/{d}', 0, 2),
             'Rectangle(width=8,height=1)',
             f'Rectangle(width={8-8/d},height=1,color=BLUE,fill_opacity=.7).shift({4/d}*LEFT)'),
            ('Pack three smaller terms into the remaining gap.',
             *[f'Rectangle(width={8/d**k-8/d**(k+1)},height=1,color={color},fill_opacity=.7).shift({4-4/d**k-4/d**(k+1)}*RIGHT)'
               for k, color in enumerate(('YELLOW', 'TEAL', 'ORANGE'), 1)],
             _text(f'{term} + {term}/{d} + {term}/{d*d} + ...', 0, -1.4)),
            f'Sum = {term} / (1 - 1/{d}) = {total}')


def _expected(key, a, b):
    """Use independent identities on the parsed inputs, never scene values."""
    if key == 'removable-limit':
        if a != b*b:
            return None
        # The punctured quotient is affine: average its neighbors.
        return ((b+1)**2 - a + a - (b-1)**2) // 2
    if key == 'tangent-slope':
        return (a*(b+1)**2 - a*(b-1)**2) // 2
    if key == 'definite-integral':
        return b**2 + a*b  # antiderivative x² + ax
    if key == 'chain-rule':
        return 2*a*a*b + 2*a  # differentiate the expanded polynomial
    if key == 'related-rates':
        return ((a+b)**2 - a*a) - b*b  # remove second-order growth
    # Solve S = a + S/b by separating the tail.
    tail, remainder = divmod(a, b-1)
    return None if remainder else a + tail


def verify(row):
    """Check prompt structure, exact result and all three spoken lines."""
    try:
        key = row['family']
        _, question, intro, method, conclusion = _LESSONS[key]
        prompt = row['prompt']
        pattern = r'([1-9][0-9]*)'.join(map(re.escape, question.split('{}')))
        for request in _REQUESTS:
            before, after = request.split('{question}')
            match = re.fullmatch(re.escape(before) + pattern + re.escape(after), prompt)
            if match:
                a, b = map(int, match.groups())
                break
        else:
            return False
        value = _expected(key, a, b)
        if value is None or row['answer'] != str(value):
            return False
        beats = row['beats']
        return (isinstance(beats, list) and len(beats) == 3
                and all(isinstance(beat, tuple) and len(beat) == 3
                        and all(isinstance(s, str) for s in beat) for beat in beats)
                and [beat[1] for beat in beats] == [
                    intro.format(a, b), method.format(a, b), conclusion.format(value)])
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False
