# V5 skills library
"""Exact applied arithmetic with answer-last traces and director plans."""

from fractions import Fraction
from math import lcm

import director
from trace_ops import _check, _eq, _integer, _lesson


INSTRUCTION = '''Return only JSON {"op":"name","args":[...],"trace":["intermediate","answer"]}.
Use integer inputs from 0 to 999 unless specified. Trace values are strings without units, answer last. Write reduced fractions as n/d and whole numbers as integers. For discount use decimal dollars without trailing fractional zeros.
rate [amount,elapsed,target] -> amount/elapsed, then that rate times target. Elapsed must be positive.
discount [whole_dollars,percent_off] -> savings, sale price. Percent 0 to 100.
seconds [hours,minutes,seconds] -> total minutes, seconds before adding leftover seconds, total seconds. Minute and second fields 0 to 59.
fracadd [a,b,c,d] for a/b + c/d -> least common denominator, first scaled numerator, second scaled numerator, their sum, reduced result. Positive denominators.
trapezoid [parallel_side,other_parallel_side,height] -> sum of parallel sides, sum times height, area. Positive dimensions.
spread [[readings]] -> minimum, maximum, maximum minus minimum. Supply 2 to 10 readings from -999 to 999.
Lesson: '''


def _rate(amount, elapsed, target):
    _check(elapsed > 0, 'elapsed time must be positive')
    unit = Fraction(amount, elapsed)
    result = unit * target
    return _lesson('Constant rate', [unit, result],
                   ['cards', [f'Amount {amount}', f'Time {elapsed}', f'Target {target}'],
                    'Known amount and times', 'Assume the rate stays constant.'],
                   _eq('Per time unit', 'Divide by the original time.', f'{amount} / {elapsed} = {unit}'),
                   _eq('Projected amount', 'Multiply by the target time.', f'{unit} * {target} = {result}'))


def _dollars(cents):
    return f'{cents // 100}.{cents % 100:02}'.rstrip('0').rstrip('.')


def _discount(price, percent):
    _integer(percent, 0, 100)
    saved_cents = price * percent
    saved = _dollars(saved_cents)
    due = _dollars(price * 100 - saved_cents)
    return _lesson('Sale price', [saved, due],
                   ['cards', [f'${price}', f'{percent}% off'], 'Original offer', 'Start with the full price.'],
                   _eq('Savings in dollars', 'Take the stated percentage of the price.',
                       f'{price} * {percent} / 100 = {saved}'),
                   _eq('Dollars due', 'Subtract the savings.', f'{price} - {saved} = {due}'))


def _seconds(h, m, s):
    _integer(m, 0, 59)
    _integer(s, 0, 59)
    minutes = h * 60 + m
    subtotal = minutes * 60
    total = subtotal + s
    return _lesson('Duration in seconds', [minutes, subtotal, total],
                   ['cards', [f'{h} h', f'{m} min', f'{s} s'], 'Duration', 'Set aside the last seconds.'],
                   _eq('Whole minutes', 'Each hour contributes sixty minutes.', f'{h} * 60 + {m} = {minutes}'),
                   _eq('Convert minutes', 'Each minute contains sixty seconds.', f'{minutes} * 60 = {subtotal}'),
                   _eq('Total seconds', 'Add the remaining seconds.', f'{subtotal} + {s} = {total}'))


def _fracadd(a, b, c, d):
    _check(b > 0 and d > 0, 'positive denominators required')
    common = lcm(b, d)
    left, right = a * (common // b), c * (common // d)
    numerator = left + right
    result = Fraction(numerator, common)
    return _lesson('Adding fractions', [common, left, right, numerator, result],
                   _eq('Two quantities', 'We need equal sized parts.', f'{a}/{b} + {c}/{d}'),
                   _eq('Common denominator', 'Find the least common multiple.', f'LCM({b}, {d}) = {common}'),
                   _eq('Equivalent fractions', 'Scale each numerator with its denominator.',
                       f'{a}/{b} = {left}/{common}', f'{c}/{d} = {right}/{common}'),
                   _eq('Add and simplify', 'Add the numerators, then reduce.',
                       f'{left} + {right} = {numerator}', f'{numerator}/{common} = {result}'))


def _trapezoid(a, b, height):
    _check(min(a, b, height) > 0, 'positive dimensions required')
    base = a + b
    double = base * height
    area = Fraction(double, 2)
    return _lesson('Trapezoid area', [base, double, area],
                   ['cards', [f'Base {a}', f'Base {b}', f'Height {height}'],
                    'Parallel sides and height', 'Place two identical trapezoids together to form a parallelogram.'],
                   _eq('Combined base', 'Add the parallel sides.', f'{a} + {b} = {base}'),
                   _eq('Area of both copies', 'Multiply by the perpendicular height.', f'{base} * {height} = {double}'),
                   _eq('One trapezoid', 'Divide by two for the original area.', f'{double} / 2 = {area}'))


def _spread(values):
    _check(type(values) is list and 2 <= len(values) <= 10, 'expected two to ten readings')
    for value in values:
        _integer(value, -999, 999)
    low, high = min(values), max(values)
    gap = high - low
    return _lesson('Range of readings', [low, high, gap],
                   ['cards', list(map(str, values)), 'Readings', 'Compare all the readings.'],
                   ['chain', [str(low), str(high)], 'Minimum to maximum', 'Select the lowest and highest values.'],
                   _eq('Range', 'Subtract the minimum from the maximum.', f'{high} - ({low}) = {gap}'))


_SKILLS = {'rate': (3, _rate), 'discount': (2, _discount), 'seconds': (3, _seconds),
           'fracadd': (4, _fracadd), 'trapezoid': (3, _trapezoid), 'spread': (1, _spread)}
OPS = set(_SKILLS)


def solve(op, args):
    _check(type(op) is str and op in _SKILLS, 'unknown operation')
    arity, skill = _SKILLS[op]
    _check(type(args) is list and len(args) == arity, 'wrong argument list')
    if op != 'spread':
        for arg in args:
            _integer(arg, 0, 999)
    trace, plan = skill(*args)
    return trace, director.validate(plan)


def examples():
    """Ten fresh cases per skill, in stable order."""
    for amount, elapsed, target, activity, unit in [
        (42, 6, 11, 'A press prints', 'posters'), (15, 4, 6, 'A pump moves', 'liters'),
        (90, 5, 3, 'A tram travels', 'blocks'), (8, 3, 12, 'A hose fills', 'tanks'),
        (25, 8, 5, 'A robot covers', 'meters'), (63, 9, 20, 'A scanner reads', 'pages'),
        (12, 1, 7, 'A sorter packs', 'boxes'), (5, 6, 9, 'A loom weaves', 'yards'),
        (0, 7, 4, 'A drain releases', 'liters'), (121, 11, 2, 'A mill grinds', 'grams')]:
        yield 'rate', [amount, elapsed, target], (
            f'{activity} {amount} {unit} in {elapsed} min. At this rate, how many {unit} in {target} min?')

    for price, percent, item in [(35, 15, 'satchel'), (120, 25, 'tent'), (19, 7, 'map'),
                                 (88, 50, 'lamp'), (60, 0, 'rug'), (12, 100, 'pass'),
                                 (7, 30, 'mug'), (245, 12, 'desk'), (99, 1, 'radio'), (51, 80, 'kite')]:
        yield 'discount', [price, percent], f'A ${price} {item} is {percent}% off. What is the sale price in dollars?'

    for h, m, s, event in [(0, 4, 17, 'song'), (1, 0, 5, 'lecture'), (2, 59, 59, 'relay'),
                            (8, 30, 0, 'shift'), (0, 0, 42, 'sprint'), (24, 0, 0, 'trial'),
                            (3, 12, 8, 'hike'), (1, 45, 36, 'film'), (36, 7, 1, 'voyage'), (0, 55, 20, 'bake')]:
        yield 'seconds', [h, m, s], f'The {event} lasted {h} h {m} min {s} s. How many seconds was that?'

    for a, b, c, d, unit in [(1, 3, 1, 6, 'cup'), (3, 4, 5, 8, 'meter'), (2, 5, 3, 5, 'hour'),
                             (1, 7, 2, 3, 'mile'), (4, 6, 2, 9, 'liter'), (0, 5, 6, 8, 'yard'),
                             (7, 3, 5, 6, 'kg'), (2, 1, 3, 10, 'ton'), (5, 12, 7, 18, 'acre'), (3, 8, 1, 4, 'pint')]:
        yield 'fracadd', [a, b, c, d], f'Combine {a}/{b} {unit} and {c}/{d} {unit}. Give the simplified total.'

    for a, b, h, item in [(8, 12, 5, 'garden'), (3, 6, 7, 'banner'), (14, 9, 4, 'deck'),
                           (5, 5, 2, 'panel'), (1, 4, 1, 'sign'), (17, 10, 9, 'sail'),
                           (20, 32, 15, 'lot'), (7, 11, 6, 'awning'), (13, 8, 3, 'stage'), (30, 18, 8, 'pond')]:
        yield 'trapezoid', [a, b, h], (
            f'A trapezoidal {item} has parallel sides {a} and {b} m and height {h} m. Area in square meters?')

    for label, values in [('Temperatures', [-4, 2, -9, 5]), ('Lap times', [28, 31, 28]),
                          ('Scores', [8, 8, 8]), ('Elevations', [-12, -3, -25]), ('Prices', [54, 19]),
                          ('Balances', [0, -20, 14, 14, 2]), ('Heights', [150, 143, 161, 152]),
                          ('Delays', [3, 7, 0, 11, 4, 1]), ('Offsets', [-15, 15]), ('Votes', [97, 101, 84, 93, 101])]:
        yield 'spread', [values], f'{label}: {", ".join(map(str, values))}. What is the range (highest minus lowest)?'
