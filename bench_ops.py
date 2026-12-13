# Bench solvers
"""Bounded bench arithmetic solvers with answer-last traces and director plans."""

from fractions import Fraction

import director
from trace_ops import _check, _eq, _integer, _lesson

OPS = {'interest', 'speed', 'share', 'unitprice'}

SPEC = (
    'Trace values are strings without units, the answer is last. '
    'interest [principal, ratePercent, years] -> interest, total, where '
    'interest = principal * ratePercent / 100 * years and total = principal + interest; '
    'principal 0 to 9999, ratePercent 0 to 100, years 0 to 999; results use trimmed decimal form. '
    'speed [distance, hours, targetHours] -> rate, projected, where rate = distance / hours '
    'as a reduced fraction and projected = rate * targetHours; distance 0 to 9999, '
    'hours 1 to 999, targetHours 0 to 999. '
    'share [total, a, b] -> a+b, shareA, shareB; total 0 to 9999, a and b 0 to 999, '
    'a+b must be positive and total must be divisible by a+b. '
    'unitprice [price, units, count] -> perUnit, totalPrice, where perUnit = price / units '
    'and totalPrice = perUnit * count; price 0 to 9999, units 1 to 999, count 0 to 999, '
    'price must be divisible by units.'
)

_ARITY = {'interest': 3, 'speed': 3, 'share': 3, 'unitprice': 3}


def _trimmed(value):
    """Format a Fraction with no trailing zeros (terminating) or as n/d."""
    value = Fraction(value)
    if value.denominator == 1:
        return str(value.numerator)
    denominator = value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        return str(value)
    places = max(twos, fives)
    scaled = abs(value.numerator) * (10 ** places // value.denominator)
    digits = str(scaled).rjust(places + 1, '0')
    whole, fraction = digits[:-places], digits[-places:].rstrip('0')
    sign = '-' if value.numerator < 0 else ''
    return f'{sign}{whole}.{fraction}' if fraction else f'{sign}{whole}'


def _interest(principal, rate_percent, years):
    interest = Fraction(principal * rate_percent * years, 100)
    total = principal + interest
    interest_text, total_text = _trimmed(interest), _trimmed(total)
    return _lesson(
        'Simple interest', [interest_text, total_text],
        ['cards', [f'${principal}', f'{rate_percent}%', f'{years} years'],
         'Principal, rate and time', 'Identify the principal, rate percent and years.'],
        _eq('Interest earned', 'Multiply principal by rate and by years.',
            f'{principal} * {rate_percent} / 100 * {years} = {interest_text}'),
        _eq('Total amount', 'Add the interest to the principal.',
            f'{principal} + {interest_text} = {total_text}'))


def _speed(distance, hours, target_hours):
    _check(hours > 0, 'hours must be positive')
    rate = Fraction(distance, hours)
    projected = rate * target_hours
    return _lesson(
        'Constant speed', [rate, projected],
        ['cards', [str(distance), f'{hours} h', f'{target_hours} h'],
         'Distance and times', 'Assume the speed stays constant.'],
        _eq('Speed per hour', 'Divide the distance by its time.',
            f'{distance} / {hours} = {rate}'),
        _eq('Projected distance', 'Multiply the rate by target hours.',
            f'{rate} * {target_hours} = {projected}'))


def _share(total, a, b):
    parts = a + b
    _check(parts > 0, 'total parts must be positive')
    _check(total % parts == 0, 'total must be divisible by a+b')
    per_part = total // parts
    share_a, share_b = per_part * a, per_part * b
    return _lesson(
        'Sharing a total', [parts, share_a, share_b],
        ['cards', [str(total), f'{a} + {b}'], 'Total and parts',
         'Add the part counts first.'],
        _eq('Total parts', 'Add the two part counts.', f'{a} + {b} = {parts}'),
        _eq('Value per part', 'Divide the total by all parts.',
            f'{total} / {parts} = {per_part}'),
        _eq('The two shares', 'Multiply one part by the value per part.',
            f'{per_part} * {a} = {share_a}', f'{per_part} * {b} = {share_b}'))


def _unitprice(price, units, count):
    _check(units > 0, 'units must be positive')
    _check(price % units == 0, 'price must be divisible by units')
    per_unit = price // units
    total = per_unit * count
    return _lesson(
        'Price for a count', [per_unit, total],
        ['cards', [f'${price}', f'{units} units', str(count)], 'Price, units and count',
         'Find the price of one unit first.'],
        _eq('Price per unit', 'Divide the price by the number of units.',
            f'{price} / {units} = {per_unit}'),
        _eq('Price for the count', 'Multiply per unit price by count.',
            f'{per_unit} * {count} = {total}'))


def solve(op, args):
    _check(type(op) is str and op in _ARITY, 'unknown operation')
    _check(type(args) is list and len(args) == _ARITY[op], 'wrong argument list')
    if op == 'interest':
        _integer(args[0], 0, 9999)
        _integer(args[1], 0, 100)
        _integer(args[2], 0, 999)
        trace, plan = _interest(*args)
    elif op == 'speed':
        _integer(args[0], 0, 9999)
        _integer(args[1], 1, 999)
        _integer(args[2], 0, 999)
        trace, plan = _speed(*args)
    elif op == 'share':
        _integer(args[0], 0, 9999)
        _integer(args[1], 0, 999)
        _integer(args[2], 0, 999)
        trace, plan = _share(*args)
    else:
        _integer(args[0], 0, 9999)
        _integer(args[1], 1, 999)
        _integer(args[2], 0, 999)
        trace, plan = _unitprice(*args)
    return trace, director.validate(plan)
