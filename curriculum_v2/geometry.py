# VisualGemma geometry lessons
"""Geometry mini-lessons. Manim is needed only by the snippet consumer."""

import math
import re


def _text(label, x, y, color="WHITE", size=26):
    return (f"Text({str(label)!r}, font_size={size}, color={color})"
            f".move_to([{x}, {y}, 0])")


def _show(*objects):
    return f"self.play(FadeIn(VGroup({', '.join(objects)})), run_time=1)"


def _lesson(family, title, question, answer, start, step, finish):
    drawing, instruction, speech, caption = start
    overlay, action, explanation, calculation = step
    label, conclusion = finish
    return dict(family=family, prompt=question, title=title, answer=str(answer), beats=[
        (instruction, speech, _show(drawing, _text(caption, 3, 1.5))),
        (action, explanation, _show(overlay, _text(calculation, 3, 0, 'YELLOW'))),
        (f"Show {label} in green.", conclusion,
         _show(_text(f"{label} = {answer}", 3, -1.6, 'GREEN', 32))),
    ])


def _trapezoid(i):
    b = 10 + i % 4 * 2
    a = 4 + i // 4 * 2
    h = 5 + (i * 3) % 7
    if a == b:
        b += 2
        a -= 2
    s = min(4.8 / b, 3.5 / h)
    x, y = -3 - b*s/2, -h*s/2
    u, v = x + (b-a)*s/2, y + h*s
    area = (a+b)*h//2
    request = ('Find the area.', 'How many square units does it cover?',
               'Calculate its area.', 'What is its area?')[i % 4]
    return _lesson('trapezoid-area', 'Trapezoid area',
        f'A trapezoid has parallel sides {a} and {b} and height {h}. {request}', area,
        (f'Polygon([{x},{y},0],[{x+b*s},{y},0],[{u+a*s},{v},0],[{u},{v},0],'
         f'color=BLUE,fill_opacity=0.2), {_text(a,-3,v+.36)}, {_text(b,-3,y-.36)}',
         'Label both parallel edges.', f'The parallel sides measure {a} and {b} units.', 'Average the bases'),
        (f'DashedLine([{u},{v},0],[{u},{y},0],color=YELLOW), {_text(h,u+.36,0)}',
         'Drop a perpendicular and label its height.',
         'Multiply the average base length by the perpendicular height.', f'({a} + {b}) / 2 × {h}'),
        ('Area', f'The trapezoid covers {area} square units in total.'))


# Integer right triangles, with the longer leg first.
_LEGS = ((4,3),(12,5),(8,6),(15,8),(12,9),(24,10),(20,15),(24,18),
         (21,20),(35,12),(40,9),(36,27),(40,30),(45,28),(48,36),(56,33))


def _diagonal(i):
    w, h = _LEGS[i]
    y = 1.85*h/w
    d = math.isqrt(w*w+h*h)
    noun = ('panel', 'screen', 'tile', 'frame')[i % 4]
    request = ('How long is its diagonal?', 'Find the distance between opposite corners.',
               'Calculate the diagonal length.', 'What is its diagonal length?')[i % 4]
    return _lesson('rectangle-diagonal', 'Across a rectangle',
        f'A rectangular {noun} measures {w} by {h} units. {request}', d,
        (f'Rectangle(width=3.7,height={2*y},color=BLUE).move_to([-3,0,0]), '
         f'{_text(w,-3,-y-.4)}, {_text(h,-5.35,0)}', 'Label the rectangle dimensions.',
         f'The rectangle measures {w} units by {h} units.', 'Adjacent sides meet at 90°'),
        (f'Line([-4.85,{-y},0],[-1.15,{y},0],color=YELLOW)', 'Connect opposite corners.',
         'Take the square root of the sum of squares.', f'd² = {w}² + {h}²'),
        ('Diagonal', f'The diagonal measures {d} units from corner to corner.'))


def _polygon(i):
    n = i + 4
    points = [[round(-3+2.2*math.sin(math.tau*k/n),6), round(2.2*math.cos(math.tau*k/n),6), 0]
              for k in range(n)]
    fan = ', '.join(f'Line({points[0]},{p},color=YELLOW,stroke_width=2)' for p in points[2:-1])
    total = (n-2)*180
    request = ('Find the sum of its interior angles.', 'What do its interior angles add up to?',
               'Calculate the interior angle sum.', 'How many degrees do its interior angles total?')[i % 4]
    return _lesson('polygon-angle-sum', 'Interior angle sum',
        f'A convex polygon has {n} sides. {request}', total,
        (f'Polygon(*{points},color=BLUE), Dot({points[0]},color=YELLOW)',
         'Highlight the top vertex.', f'Choose one vertex of this polygon with {n} sides.', f'{n} sides'),
        (fan, 'Draw every diagonal from that vertex.',
         f'These diagonals form {n-2} triangles of 180 degrees each.', f'({n} − 2) × 180°'),
        ('Degrees', f'The interior angles add up to {total} degrees.'))


def _angles(i):
    a = 32 + i*7
    b = 180-a
    t = round(math.radians(a), 8)
    tip = [round(-3+2.3*math.cos(t),6), round(-.9+2.3*math.sin(t),6), 0]
    request = ('Find the other angle.', 'What is the remaining angle?',
               'Calculate the adjacent angle.', 'How large is the second angle?')[i % 4]
    return _lesson('supplementary-angles', 'A straight angle',
        f'A ray splits a straight angle into two angles. One measures {a} degrees. {request}', b,
        (f'Line([-5.6,-.9,0],[-.4,-.9,0]), Line([-3,-.9,0],{tip}), '
         f'Arc(radius=.85,angle={t},arc_center=[-3,-.9,0],color=BLUE), '
          + _text(f'{a}°',round(-3+1.65*math.cos(t/2),6),round(-.9+1.65*math.sin(t/2),6),'BLUE'),
         'Mark the given angle in blue.', 'The two angles together form a straight line.', 'Straight angle: 180°'),
        (f'Arc(radius=.85,start_angle={t},angle=PI-{t},arc_center=[-3,-.9,0],color=YELLOW)',
         'Trace the remaining arc.', f'Subtract the known {a} degrees from 180 degrees.', f'180° − {a}°'),
        ('Degrees', f'The yellow angle therefore measures {b} degrees.'))


def _chord(i):
    half, d = _LEGS[i]
    if i % 2:
        half, d = d, half
    r = math.isqrt(d*d+half*half)
    length = 2*half
    y, x = 2.2*d/r, 2.2*half/r
    request = ('Find the chord length.', 'How long is the chord?',
               'Calculate the full chord length.', 'What is the length of this chord?')[i % 4]
    return _lesson('circle-chord', 'Circle chord length',
        f'A circle has radius {r}. A chord lies {d} units from the center. {request}', length,
        (f'Circle(radius=2.2,color=BLUE).move_to([-3,0,0]), Dot([-3,0,0]), '
         f'Line([{-3-x},{y},0],[{-3+x},{y},0]), DashedLine([-3,0,0],[-3,{y},0])',
         'Draw the chord and perpendicular from the center.',
         'The perpendicular from the center bisects the chord.', f'Radius {r}, distance {d}'),
        (f'Polygon([-3,0,0],[-3,{y},0],[{-3+x},{y},0],color=YELLOW,fill_opacity=.25)',
         'Highlight the right triangle with a radius as hypotenuse.',
         'Subtract the squared distance from the squared radius.', f'Half length² = {r}² − {d}²'),
        ('Chord', f'Double the square root to get {length} units.'))


def _cube(i):
    edge = i+2
    area = 6*edge**2
    def face(x, y, color):
        return (f'Square(side_length=1.25,color={color},fill_opacity=.3)'
                f'.move_to([{x-3.6},{y},0])')
    rest = ', '.join(face(x,y,'YELLOW') for x,y in
                     [(-1.25,0),(1.25,0),(2.5,0),(0,1.25),(0,-1.25)])
    noun = ('box', 'block', 'package', 'container')[i % 4]
    request = ('Find its total surface area.', 'What is its outer surface area?',
               'How much paper covers every face without overlap?', 'Calculate the area of all faces combined.')[i % 4]
    return _lesson('cube-surface-area', 'Unfold a cube',
        f'A closed cube-shaped {noun} has edge length {edge} units. {request}', area,
        (face(0,0,'BLUE'), 'Show one square face in blue.',
         f'Each square face has sides of {edge} units.', f'One face: {edge} × {edge}'),
        (rest, 'Complete the cross-shaped cube net.', 'Unfolding the cube reveals six identical square faces.', f'6 × {edge**2}'),
        ('Area', f'The total surface area is {area} square units.'))


def lessons():
    for build in (_trapezoid, _diagonal, _polygon, _angles, _chord, _cube):
        for i in range(16):
            yield build(i)


def _solve(family, prompt):
    """Independent checks using decomposition, turns, and trigonometry."""
    numbers = list(map(int, re.findall(r'\d+', prompt)))
    if not numbers or min(numbers) <= 0:
        raise ValueError
    if family == 'trapezoid-area' and 'parallel sides' in prompt:
        a, b, h = numbers
        return a*h + (b-a)*h/2
    if family == 'rectangle-diagonal' and 'rectangular' in prompt:
        w, h = numbers
        return w / math.cos(math.atan2(h, w))
    if family == 'polygon-angle-sum' and 'convex polygon' in prompt:
        n, = numbers
        return n*180 - 360  # Exterior turns make one revolution.
    if family == 'supplementary-angles' and 'straight angle' in prompt:
        a, = numbers
        return math.degrees(math.acos(-math.cos(math.radians(a))))
    if family == 'circle-chord' and 'radius' in prompt:
        r, d = numbers
        return 2*r*math.sin(math.acos(d/r))
    if family == 'cube-surface-area' and 'cube-shaped' in prompt:
        e, = numbers
        return 4*e*e + 2*e*e  # Side strip plus the two caps.
    raise ValueError


def verify(row):
    try:
        answer = row['answer']
        expected = _solve(row['family'], row['prompt'])
        if answer != str(round(expected)) or abs(expected-round(expected)) > 1e-8:
            return False
        first, second, last = row['beats']
        for _, speech, _ in (first, second, last):
            if not isinstance(speech, str) or not 6 <= len(speech.split()) <= 11:
                return False
        return re.findall(r'\d+(?:\.\d+)?', last[1]) == [answer]
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
