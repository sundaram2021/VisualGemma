# VisualGemma CS lessons
"""Deterministic, in-memory CS examples. Only the emitted snippets use Manim."""

import re


def _beat(direction, speech, drawing):
    return direction, speech, drawing + '\nself.play(FadeIn(layer), run_time=1)'


def _label(text, y, color='WHITE'):
    return (f'layer = Text({text!r}, font_size=32, color={color})\n'
            f'layer = VGroup(layer.scale_to_fit_width(min(layer.width, 11.6)).move_to([0, {y}, 0]))')


def _row(family, title, prompt, result, first, second, final, caption):
    last = _beat('Reveal ' + caption + ' in green.', final, _label(caption, -2.55, 'GREEN'))
    return dict(family=family, title=title, prompt=prompt, answer=str(result),
                beats=[first, second, last])


def _request(i, facts, questions):
    lead = ('Consider ', 'You are given ', 'Start with ', 'Suppose you have ')[i // 4]
    return lead + facts + '. ' + questions[i % 4]


def _binary(i, bits):
    prompt = _request(i, f'the unsigned binary word {bits}', (
        'What decimal value does it store?', 'Convert it to decimal.',
        'Read the register as a decimal integer.', 'Find its base-ten equivalent.'))
    weights = [2 ** j for j in reversed(range(len(bits)))]
    active = [w for w, b in zip(weights, bits) if b == '1']
    result = sum(active)
    return _row('binary-place-value', 'Reading Binary', prompt, result,
        _beat('Align each bit above its positional weight.',
              'Read the bits with the smallest weight on the right.',
              f'''digits = {bits!r}
weights = {weights!r}
layer = VGroup(*[VGroup(Text(b, font_size=38), Text(str(w), font_size=26, color=BLUE)).arrange(DOWN, buff=0.4) for b, w in zip(digits, weights)])
for j, column in enumerate(layer):
    column.move_to([(j - 3.5) * 1.4, 1.35, 0])'''),
        _beat('Frame the ones and list their weights.',
              'Only positions containing a one contribute their weights.',
              'marks = VGroup(*[SurroundingRectangle(c, buff=0.12) for c, b in zip(layer, digits) if b == "1"])\n'
              + _label(' + '.join(map(str, active)), -0.85, 'YELLOW') + '\nlayer.add(marks)'),
        f'Those weights add up to {result} in decimal.', f'Decimal value = {result}')


def _blocks(i, size, capacity):
    prompt = _request(i, f'a file of {size} bytes and disk blocks holding {capacity} bytes each', (
        'How many blocks must be allocated?', 'Find the minimum block count for its data.',
        'How many blocks hold the entire file?', 'Count the blocks needed, including any partial block.'))
    full, extra = divmod(size, capacity)
    result = full + bool(extra)
    return _row('disk-block-allocation', 'Disk Block Allocation', prompt, result,
        _beat('Draw one blue square per completely filled block.',
              f'Pack {size} bytes into blocks holding {capacity} bytes each.',
              _label(f'{size} bytes   /   {capacity} per block', 2.1) + f'''
cells = VGroup(*[Square(side_length=0.72, color=BLUE, fill_opacity=0.7) for _ in range({full})])
cells.arrange(RIGHT, buff=0.12).move_to([-0.42, 0.65, 0])
layer.add(cells)'''),
        _beat('Show the remainder and fill any partial block proportionally.',
              f'After {full} full blocks, {extra} bytes remain unpacked.',
              _label(f'{full} full blocks   |   {extra} bytes left', -0.95, 'YELLOW') + (f'''
box = Square(side_length=0.72, color=YELLOW).next_to(cells, RIGHT, buff=0.12)
part = Rectangle(width={0.72 * extra / capacity}, height=0.72, color=YELLOW, fill_opacity=0.7).move_to(box).align_to(box, LEFT)
layer.add(box, part)''' if extra else '')),
        f'The file needs {result} disk blocks in total.', f'Allocate {result} blocks')


def _loops(i, n):
    prompt = _request(i, f'a loop where i runs from 1 through {n} and each iteration prints i dots', (
        'How many dots appear altogether?', 'Count the dots printed across all iterations.',
        'What is the final dot count?', 'Find the total number of printed dots.'))
    result = n * (n + 1) // 2
    return _row('nested-loop-count', 'Counting Loop Output', prompt, result,
        _beat('Build a triangle with one dot row per iteration.',
              f'Across {n} iterations, each row gains one dot.',
              f'''n = {n}
step = 3.45 / n
layer = VGroup(*[Dot([(j - n / 2) * step, 2.3 - i * step, 0], radius=step * 0.33, color=BLUE) for i in range(n) for j in range(i + 1)])'''),
        _beat('Complete the rectangle with a rotated gold copy.',
              'A rotated copy completes a rectangle with twice the dots.',
              'copy_dots = layer.copy().rotate(PI).shift(RIGHT * step).set_color(YELLOW)\n'
              + _label(f'{n} rows  x  {n + 1} dots  /  2', -1.65) + '\nlayer.add(copy_dots)'),
        f'Halving the rectangle gives {result} original dots.', f'Printed dots = {result}')


def _address(i, base, cols, width, r, c):
    prompt = _request(i, f'a packed row-major array starting at byte {base}, with {cols} columns and {width} bytes per element', (
        'Find the starting byte address', 'Calculate the first byte address',
        'What is the starting byte address', 'Locate the first byte by address'))
    prompt += f' of row {r}, column {c} using zero-based indices' + ('?' if i % 4 == 2 else '.')
    index = r * cols + c
    result = base + width * index
    return _row('row-major-address', 'Row-Major Addresses', prompt, result,
        _beat('Draw the array and mark the target cell in gold.',
              f'Locate row {r}, column {c}, counting both from zero.',
              f'''grid = VGroup(*[Rectangle(width=0.89, height=0.45, color=BLUE) for _ in range({(r + 1) * cols})])
grid.arrange_in_grid(rows={r + 1}, cols={cols}, buff=0.06).move_to(UP * 1.05)
grid[{index}].set_fill(YELLOW, opacity=0.9)
layer = grid'''),
        _beat('Shade preceding cells and convert their count into bytes.',
              f'Skip {index} elements, each occupying {width} bytes.',
              _label(f'({r} x {cols} + {c}) x {width} = {index * width} bytes', -1.16)
              + f'\nlayer.add(grid[:{index}].copy().set_fill(BLUE, opacity=0.55))'),
        f'Adding the offset to {base} gives address {result}.', f'{base} + {index * width} = {result}')


def _cycles(i, adds, loads, cost):
    prompt = _request(i, f'a processor executing {adds} additions at one cycle each and {loads} loads at {cost} cycles each, without overlap', (
        'How many cycles elapse?', 'Calculate the total cycle count.',
        'How many clock cycles does this take?', 'Count the cycles for the whole sequence.'))
    result = adds + loads * cost
    return _row('instruction-cycle-count', 'Processor Cycles', prompt, result,
        _beat('Divide a timeline into one blue tile per addition.',
              f'Each of these {adds} additions takes one clock cycle.',
              _label(f'{adds} additions   |   {loads} loads', 2.08) + f'''
unit = 11 / {result}
layer.add(*[Rectangle(width=unit, height=0.72, color=BLUE, fill_opacity=0.65).move_to([-5.5 + (j + 0.5) * unit, 0.64, 0]) for j in range({adds})])'''),
        _beat('Append wider gold load intervals to the timeline.',
              f'Now append {loads} loads lasting {cost} cycles each.',
              _label(f'{adds} + {loads} x {cost}', -0.93, 'YELLOW') + f'''
layer.add(*[Rectangle(width=unit * {cost}, height=0.72, color=YELLOW, fill_opacity=0.6).move_to([-5.5 + ({adds} + (j + 0.5) * {cost}) * unit, 0.64, 0]) for j in range({loads})])'''),
        f'Together these instructions consume {result} clock cycles.', f'Total = {result} cycles')


def _runs(i, counts):
    tokens = [f'{letter}:{count}' for letter, count in zip('ABCA', counts)]
    prompt = _request(i, 'the run-length stream ' + ', '.join(tokens) + ' in symbol:count format', (
        'How many symbols does it decode to?', 'Find the decoded length in symbols.',
        'Count the characters after expansion.', 'What is the uncompressed character count?'))
    expanded = [token[0] * count for token, count in zip(tokens, counts)]
    result = sum(counts)
    return _row('run-length-decoding', 'Expanding Runs', prompt, result,
        _beat('Space the four encoded runs across the screen.',
              'Each colon separates a symbol from its repetition count.',
              f'''tokens = {tokens!r}
layer = VGroup(*[Text(t, font_size=34, color=BLUE).move_to([(j - 1.5) * 3, 1.95, 0]) for j, t in enumerate(tokens)])'''),
        _beat('Point each token toward its expanded string.',
              f'The first run produces {counts[0]} copies of A.',
              f'''strings = {expanded!r}
layer = VGroup()
for j, s in enumerate(strings):
    x = (j - 1.5) * 3
    word = Text(s, font_size=26, color=YELLOW)
    word.scale_to_fit_width(min(word.width, 2.6)).move_to([x, -0.55, 0])
    layer.add(Arrow([x, 1.45, 0], [x, -0.1, 0], buff=0.12), word)'''),
        f'Joining all four runs produces {result} decoded characters.',
        ' + '.join(map(str, counts)) + f' = {result}')


def lessons():
    for i in range(16):
        yield _binary(i, format(131 + 7 * i, '08b'))
        capacity = (64, 128, 256, 512)[i % 4]
        yield _blocks(i, (2 + i % 10) * capacity + (i * 27 % capacity), capacity)
        yield _loops(i, 4 + i)
        yield _address(i, 1024 + 128 * i, 5 + i % 5, 2 ** (i % 4), 1 + i % 5, (3 * i) % 5)
        yield _cycles(i, 3 + i, 2 + i % 6, 2 + i % 4)
        yield _runs(i, (2 + i % 4, 1 + i // 4, 2 + (i * 3) % 6, 1 + i % 7))


def verify(row):
    """Solve from the request alone, then check the spoken lesson against it."""
    try:
        prompt = row['prompt']
        family = row['family']
        numbers = re.findall(r'\d+', prompt)
        if any(len(n) > 8 or int(n) > 10000 for n in numbers if family != 'binary-place-value'):
            return False
        args = tuple(map(int, numbers))
        if family == 'binary-place-value':
            bits, = numbers
            expected = int(bits, 2)
            if not re.fullmatch('[01]{8}', bits):
                return False
            if f'digits = {bits!r}' not in row['beats'][0][2]:
                return False
            narration = [[], [], [str(expected)]]
        elif family == 'disk-block-allocation':
            size, capacity = args
            expected = -(-size // capacity)
            full = size // capacity
            narration = [numbers, [str(full), str(size - full * capacity)], [str(expected)]]
        elif family == 'nested-loop-count':
            start, stop = args
            expected = sum(range(start, stop + 1))
            narration = [[str(stop)], [], [str(expected)]]
        elif family == 'row-major-address':
            base, cols, width, r, c = args
            expected = base
            for _ in range(r):
                expected += cols * width
            expected += c * width
            narration = [numbers[-2:], [str((expected - base) // width), str(width)],
                         [str(base), str(expected)]]
        elif family == 'instruction-cycle-count':
            adds, loads, cost = args
            expected = sum([1] * adds + [cost] * loads)
            narration = [numbers[:1], numbers[1:], [str(expected)]]
        elif family == 'run-length-decoding':
            expected = len(''.join(ch * int(k) for ch, k in re.findall(r'([ABC]):(\d+)', prompt)))
            narration = [[], numbers[:1], [str(expected)]]
        else:
            return False
        if row['answer'] != str(expected) or len(row['beats']) != 3:
            return False
        spoken = [s for _, s, _ in row['beats']]
        return all(isinstance(s, str) and 6 <= len(s.split()) <= 11
                   and re.findall(r'\d+', s) == values
                   for s, values in zip(spoken, narration))
    except (KeyError, IndexError, TypeError, ValueError, ArithmeticError):
        return False
