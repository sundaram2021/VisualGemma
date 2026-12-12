# V4 executable training traces
"""Bounded worked examples. The last trace entry is always the answer."""

import json
import re


_ARITY = dict(affine=3, basket=4, steps=3, tiles=4, dispatch=2, walk=1, bits=1, scale=2)
OPS = set(_ARITY)


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _integer(value, low=-99, high=99):
    _check(type(value) is int and low <= value <= high, f'expected integer in [{low}, {high}]')


def _eq(caption, speech, *lines):
    return ['equation', list(lines), caption, speech]


def _lesson(title, values, *shots):
    return list(map(str, values)), {'title': title, 'shots': list(shots)}


def _dispatch(queue, n):
    _check(type(queue) is list and len(queue) <= 10, 'expected at most ten items')
    _integer(n, 0, len(queue))
    for item in queue:
        if type(item) is int:
            _integer(item)
        else:
            _check(type(item) is str and 1 <= len(item) <= 12 and item.isprintable()
                   and item.strip(), 'invalid queue label')

    def state(items):
        return json.dumps(items, ensure_ascii=False, separators=(',', ':'))

    def show(items, caption, speech):
        if not items:
            return _eq(caption, speech, '[]')
        return ['cards', list(map(str, items)), caption, speech]

    trace = [state(queue[i:]) for i in range(1, n + 1)] or [state(queue)]
    if 2 <= n <= 4:
        return _lesson('First in, first out',trace,show(queue,'Front on the left','Start at the left end.'),
                       *(show(queue[j+1:],f'Removed {queue[j]}',f'Remove {queue[j]} and keep the remaining order.') for j in range(n)))
    return _lesson('First in, first out', trace,
                   show(queue, 'Front on the left', 'Read the queue from left to right.'),
                   show(queue[:n], f'Removed: {n}', f'Take {n} items from the front.'),
                   show(queue[n:], 'Remaining queue', 'The remaining items keep their order.'))


def _walk(edges):
    _check(type(edges) is list and 1 <= len(edges) <= 9, 'expected one to nine edges')
    labels, totals = [], []
    previous = None
    total = 0
    for edge in edges:
        _check(type(edge) is list and len(edge) == 3, 'expected [source, destination, weight]')
        u, v, weight = edge
        for node in (u, v):
            _check(type(node) is str and len(node) == 1 and node.isascii() and node.isalpha(),
                   'expected single letter node')
        _check(previous is None or previous == u, 'disconnected path')
        _integer(weight)
        previous = v
        labels.append(f'{u}>{v}: {weight}')
        total += weight
        totals.append(total)
    return _lesson('Path weight', totals,
                   ['chain', labels, 'Edges and weights', 'Follow each edge in order.'],
                   ['chain', list(map(str, totals)), 'Running weight', 'Add each weight to the previous total.'],
                   _eq('Total weight', f'The path weighs {total}.', f'Weight = {total}'))


def _bits(digits):
    _check(type(digits) is str and re.fullmatch('[01]{1,10}', digits), 'expected 1-10 bits')
    trace = []
    value = 0
    for bit in digits:
        doubled = value * 2
        value = doubled + int(bit)
        trace.extend((doubled, value))
    return _lesson('Binary to decimal', trace,
                   ['cards', list(digits), 'Binary digits', 'Start at zero and read left to right.'],
                   ['cards', list(map(str, trace[::2])), 'Before adding each bit', 'Double the previous value.'],
                   ['chain', list(map(str, trace[1::2])), 'After adding each bit', 'Now add the current bit.'],
                   _eq('Decimal value', f'The decimal value is {value}.', f'{digits} (binary) = {value} (decimal)'))


def solve(op, args):
    _check(type(op) is str and op in _ARITY, 'unknown operation')
    _check(type(args) is list and len(args) == _ARITY[op], 'wrong argument list')
    if op == 'dispatch':
        return _dispatch(*args)
    if op == 'walk':
        return _walk(*args)
    if op == 'bits':
        return _bits(*args)

    for arg in args:
        _integer(arg, {'basket': 0, 'tiles': 1}.get(op, -99))
    if op == 'affine':
        x, m, b = args
        product = m * x
        result = product + b
        return _lesson('An affine rule', [product, result],
                       _eq('Substitute the input', f'Put {x} in place of x.', f'f(x) = {m}x {b:+}', f'x = {x}'),
                       _eq('Multiply first', 'Multiply the input by its coefficient.', f'{m} * ({x}) = {product}'),
                       _eq('Apply the offset', f'The output is {result}.', f'{product} {b:+} = {result}'))

    if op == 'basket':
        a, p, b, q = args
        first, second = a * p, b * q
        total = first + second
        return _lesson('Basket cost', [first, second, total],
                       ['cards', [f'{a} at {p}', f'{b} at {q}'], 'Quantity and price', 'Group items by price.'],
                       _eq('Line costs', 'Multiply each quantity by its price.',
                           f'{a} * {p} = {first}', f'{b} * {q} = {second}'),
                       _eq('Total cost', f'Together they cost {total}.', f'{first} + {second} = {total}'))

    if op == 'tiles':
        w, h, cw, ch = args
        _check(cw <= w and ch <= h, 'cut must fit the rectangle')
        area, cut = w * h, cw * ch
        left = area - cut
        return _lesson('Area after a cut', [area, cut, left],
                       _eq('Original rectangle', 'Multiply width by height.', f'{w} * {h} = {area}'),
                       _eq('Cutout', 'Find the area removed.', f'{cw} * {ch} = {cut}'),
                       _eq('Remaining area', f'{left} square units remain.', f'{area} - {cut} = {left}'))

    start, n = args[0], args[-1]
    _integer(n, 0, 9)
    doubling = op == 'scale'
    rule = 'Multiply by 2' if doubling else f'Add {args[1]}'
    values = [start]
    for _ in range(n):
        last = values[-1]
        values.append(last * 2 if doubling else last + args[1])
    return _lesson('Repeated doubling' if doubling else 'Equal steps', values[1:] or values,
                   _eq('Starting point', f'Start at {start}.', f'Start = {start}', f'Repetitions = {n}'),
                   ['chain', list(map(str, values)), rule, f'{rule} at each step.'],
                   _eq('Final value', f'After {n} steps we reach {values[-1]}.', f'Result = {values[-1]}'))


def examples():
    """Yield a fresh set of argument lists in a reproducible order."""
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    for i in range(18):
        style = i % 3
        x, m, b = i - 8, (5 * i % 13) - 6, (7 * i % 23) - 11
        yield 'affine', [x, m, b], (
            f'What does f(x) = {m}x {b:+} return at x = {x}?',
            f'A sensor multiplies its reading by {m}, then adds {b}. Convert a reading of {x}.',
            f'Find y on the line y = {m}x {b:+} when x is {x}.')[style]

        a, p, c, q = 2 + i % 7, 3 + i % 9, 2 + i % 5, 1 + i % 4
        yield 'basket', [a, p, c, q], (
            f'How much for {a} sketchbooks at ${p} each and {c} pens at ${q} each?',
            f'We bought {a} day passes for ${p} apiece plus {c} maps for ${q} each. Total cost?',
            f'A baker sells {a} loaves at ${p} each and {c} buns at ${q} each. Find the revenue.')[style]

        start, n = 12 + i, 2 + i % 8
        delta = (2 + i % 5) * (-1 if i % 2 else 1)
        yield 'steps', [start, delta, n], (
            f'Start at {start} on a number line. Where do {n} jumps of {delta} land?',
            f'At noon it is {start} degrees. The hourly change is {delta} degrees. What about {n} hours later?',
            f'A score begins at {start} and changes by {delta} per round. Find it after {n} rounds.')[style]

        w, h, cw, ch = i + 7, 6 + i % 8, 1 + i % 6, 2 + i % 4
        yield 'tiles', [w, h, cw, ch], (
            f'Cut a {cw} by {ch} corner from a {w} by {h} sheet. What area remains?',
            f'A {w} by {h} courtyard contains a {cw} by {ch} pond. How much area needs paving?',
            f'Remove a {cw} by {ch} block from a {w} by {h} grid. How many unit tiles are left?')[style]

        items = list(alphabet[i:i + 4 + i % 4])
        count = 1 + i % (len(items) - 1)
        line = ', '.join(items)
        yield 'dispatch', [items, count], (
            f'Print jobs arrive in order: {line}. Which jobs remain in order after {count} finish?',
            f'The line runs front to back: {line}. Who remains, in order, after serving {count}?',
            f'A FIFO buffer holds {line}, oldest first. List its contents after {count} reads.')[style]

        edges = [[alphabet[i+j], alphabet[i+j+1], 1 + (i + 5*j) % 12] for j in range(2 + i % 5)]
        route = ', '.join(f'{u} to {v} ({weight})' for u, v, weight in edges)
        yield 'walk', [edges], (
            f'Trail lengths in miles: {route}. How far is the full hike?',
            f'Add the edge weights along this directed walk: {route}.',
            f'Each leg takes the minutes shown: {route}. How long is the trip?')[style]

        digits = format(5 + i * i + i, '08b' if style == 1 else 'b')
        yield 'bits', [digits], (
            f'Convert binary {digits} to decimal.',
            f'An unsigned byte reads {digits}. What number is that in base ten?',
            f'A binary counter shows {digits}. What is its decimal reading?')[style]

        seed = i + 2
        yield 'scale', [seed, n], (
            f'A pattern starts with {seed} dots and doubles each round. How many after {n} rounds?',
            f'Double {seed} exactly {n} times. What do you get?',
            f'Each level doubles a bonus initially worth {seed} points. Find its value after {n} levels.')[style]
