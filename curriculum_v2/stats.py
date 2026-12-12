# VisualGemma statistics lessons
"""Small, deterministic data lessons. Only the emitted snippets require Manim."""

import re
from collections import Counter
from itertools import accumulate


_CONTEXTS = (
    'ticket sales', 'library visits', 'bike rentals', 'parcel deliveries',
    'trail sightings', 'bus arrivals', 'seedling counts', 'game scores',
    'cafe orders', 'museum visits', 'book returns', 'bird counts',
    'race entries', 'fruit sales', 'page views', 'swim laps',
)

_QUESTIONS = {
    'middle-value': ('Find the median.', 'What is the middle reading after sorting?',
                     'Report the median count.', 'Which value occupies the central rank?'),
    'most-frequent': ('Which count occurs most often?', 'Identify the mode.',
                      'What is the most common reading?', 'Which number appears most frequently?'),
    'data-range': ('Calculate the range.', 'How far apart are the extremes?',
                   'Find the largest count minus the smallest.', 'What is the range of these readings?'),
    'running-total': ('How many in all through day {k}?', 'Total the first {k} days.',
                      'Find the cumulative count at the end of day {k}.', 'Add days 1 through {k}, inclusive.'),
    'missing-category': ('What count belongs to the remaining group?', 'Find the missing group size.',
                         'How many are in the last group?', 'Recover the unlisted category count.'),
    'pictograph-key': ('What total does the chart represent?', 'Decode the count shown.',
                       'How many items do the symbols represent?', 'Find the actual count using the key.'),
}

_SPEECH = {
    'middle-value': ('Sort the readings from smallest to largest.',
                     'Pair off cards equally from both ends.',
                     'The unpaired card gives a median of {}.'),
    'most-frequent': ('Stack one dot for each matching observation.',
                      'The tallest stack marks the most frequent reading.',
                      'Its label tells us the mode is {}.'),
    'data-range': ('Plot each count along the same number line.',
                   'Measure the gap between the two outermost points.',
                   'Subtracting the smallest from the largest gives {}.'),
    'running-total': ('Each bar shows the count for one day.',
                      'Include every day through the highlighted cutoff.',
                      'Those daily counts add up to {}.'),
    'missing-category': ('These groups together account for the entire total.',
                         'Combine the known groups before subtracting their subtotal.',
                         'That leaves {} items for the missing group.'),
    'pictograph-key': ('Each diamond stands for the same number of items.',
                       'Multiply the diamond count by the key value.',
                       'Together the diamonds represent {} individual items.'),
}


def _row(family, i, data, title, answer, first, second, result, k=None):
    question = _QUESTIONS[family][i % 4].format(k=k)
    prompt = f'Daily {_CONTEXTS[i]}: {data}. {question}'
    speech = _SPEECH[family]
    beats = []
    for j, (instruction, code) in enumerate((first, second, (
            f'Show {result} below the diagram.',
            f'out = Text({result!r}, font_size=36, color=GREEN).move_to([0,-2.55,0])'))):
        target = ('chart', 'guide', 'out')[j]
        code += f'\nself.play(FadeIn({target}), run_time=1)'
        beats.append((instruction, speech[j].format(answer), code))
    return dict(family=family, prompt=prompt, title=title, answer=str(answer), beats=beats)


def _numbers(values):
    return ', '.join(map(str, values))


def lessons():
    for i, values in enumerate((
        [9, 3, 14, 6, 2], [15, 21, 8, 11, 30, 19, 4], [44, 17, 23], [6, 0, 6, 4, 9],
        [12, 41, 25, 31, 10], [33, 28, 8, 7, 19, 24, 20], [5, 2, 1], [82, 70, 94, 60, 78],
        [32, 18, 26, 26, 40], [51, 39, 45, 56, 67, 42, 49], [16, 11, 9], [13, 7, 2, 16, 8],
        [52, 71, 63, 75, 88], [23, 30, 12, 24, 10, 39, 11], [91, 68, 72], [17, 6, 13, 5, 21],
    )):
        ordered = sorted(values)
        m = len(values) // 2
        a = ordered[m]
        yield _row('middle-value', i, _numbers(values), 'Finding the median', a,
                   ('Lay out sorted number cards.',
                    f'cards = {ordered}\n'
                    'chart = VGroup(*(VGroup(Square(side_length=1.1, color=BLUE), Text(str(v), font_size=30)) for v in cards)).arrange(RIGHT, buff=.32).shift(UP*.7)'),
                   ('Match opposite cards with colored marks and box the center.',
                    f'mid = {m}\n'
                    'guide = VGroup(SurroundingRectangle(chart[mid], color=YELLOW), *(Dot(card.get_center()+DOWN, color=[RED, GREEN, BLUE][abs(j-mid)-1]) for j,card in enumerate(chart) if j != mid))'),
                   f'Median = {a}')

    for i, values in enumerate((
        [4, 6, 4, 2, 7], [12, 9, 11, 9, 12, 9], [8, 5, 8, 8, 7], [0, 2, 1, 0, 3, 0],
        [14, 11, 17, 14, 18], [3, 2, 3, 4, 4, 3, 3], [6, 5, 7, 5, 6, 6], [22, 18, 22, 20],
        [31, 29, 29, 32, 28, 29], [41, 45, 42, 41, 41], [7, 8, 5, 7, 9], [5, 4, 5, 5, 3, 4],
        [19, 15, 15, 17, 15], [21, 23, 21, 24, 23, 21], [70, 75, 71, 75], [10, 11, 10, 12, 10],
    )):
        counts = Counter(values)
        a = counts.most_common(1)[0][0]
        columns = sorted(counts.items())
        yield _row('most-frequent', i, _numbers(values), 'Reading the mode', a,
                   ('Build labeled columns of dots.',
                    f'columns = {columns}\n'
                    'chart = VGroup(*(VGroup(Text(str(v),font_size=28).move_to([2*j,-.7,0]), *(Dot([2*j,.52*r,0],radius=.17,color=BLUE) for r in range(n))) for j,(v,n) in enumerate(columns))).shift(LEFT*(len(columns)-1))'),
                   ('Outline the tallest column including its label.',
                    f'guide = SurroundingRectangle(chart[{sorted(counts).index(a)}], buff=.22, color=YELLOW)'),
                   f'Mode = {a}')

    for i, values in enumerate((
        [6, 12, 3, 15], [37, 19, 25, 30], [14, 6, 10], [0, 7, 4, 10, 2],
        [16, 31, 21, 25], [8, 3, 6], [44, 32, 55, 39], [87, 60, 95, 74],
        [31, 40, 26, 34], [53, 23, 37], [11, 18, 15, 22, 8, 27], [2, 6, 4],
        [66, 42, 54, 61], [29, 45, 38], [90, 50, 61, 82, 72], [24, 15, 18, 21],
    )):
        lo, hi = min(values), max(values)
        a = hi - lo
        yield _row('data-range', i, _numbers(values), 'Measuring the range', a,
                   ('Space labeled observations proportionally along a line.',
                    f'points = {values}\n'
                    f'xs = [10*(v-{lo})/{a}-5 for v in points]\n'
                    'chart = VGroup(Line([-5.5,0,0],[5.5,0,0]), *(VGroup(Dot([x,0,0],radius=.12,color=BLUE),Text(str(v),font_size=26).move_to([x,-.55,0])) for v,x in zip(points,xs)))'),
                   ('Span the endpoints with a double arrow.',
                    f'guide = VGroup(DoubleArrow([-5,.85,0],[5,.85,0],buff=0,color=YELLOW), Text("{hi} - {lo}",font_size=32).shift(UP*1.55))'),
                   f'Range = {a}')

    for i, (k, values) in enumerate((
        (2,[8,5,7,12]), (3,[17,8,9,15,3]), (4,[5,6,3,8,12]), (2,[21,18,12]),
        (3,[4,7,6,2]), (4,[8,9,11,7,10,6]), (2,[13,16,17,9]), (3,[22,16,25,14]),
        (4,[12,19,9,11,15]), (2,[43,26,30,55,18]), (3,[6,10,9,11]), (5,[3,7,6,5,9,4]),
        (3,[24,33,19,15,21]), (2,[15,26,21]), (4,[31,14,17,22,40]), (3,[8,12,7,5,16]),
    )):
        a = sum(values[:k])
        yield _row('running-total', i, _numbers(values), 'Counting through a day', a,
                   ('Draw chronological bars with day and count labels.',
                    f'days = {values}\n'
                    'heights = [2.45*v/max(days) for v in days]\n'
                    'chart = VGroup(*(VGroup(Rectangle(width=.85,height=h,color=BLUE,fill_opacity=.6).move_to([1.7*j,h/2-.8,0]),Text(str(v),font_size=24).move_to([1.7*j,h-.45,0]),Text("Day "+str(j+1),font_size=20).move_to([1.7*j,-1.2,0])) for j,(v,h) in enumerate(zip(days,heights)))).shift(LEFT*.85*(len(days)-1))'),
                   (f'Frame days one through {k}.',
                    f'guide = SurroundingRectangle(chart[:{k}],buff=.2,color=YELLOW)'),
                   f'Total = {a}', k)

    for i, (total, known) in enumerate((
        (50,[12,18]), (86,[25,18,12]), (36,[17,10]), (100,[24,31,18]),
        (42,[9,17]), (60,[13,21,15]), (75,[26,14]), (90,[15,24,18]),
        (64,[21,19,10]), (120,[38,42]), (48,[12,18]), (33,[7,6,8]),
        (150,[45,29,33]), (80,[17,25,16]), (200,[60,51,35]), (54,[13,16]),
    )):
        subtotal = sum(known)
        a = total - subtotal
        data = f'total {total}, all but one group listed ({_numbers(known)})'
        yield _row('missing-category', i, data, 'The missing group', a,
                   ('Partition a total strip and mark the unknown section.',
                    f'parts = {known+[a]}\n'
                    'strip = VGroup(*(Rectangle(width=10*v/sum(parts),height=1,color=BLUE if j<len(parts)-1 else YELLOW,fill_opacity=.25) for j,v in enumerate(parts))).arrange(RIGHT,buff=0).shift(UP*.6)\n'
                    'labels = VGroup(*(Text(str(v) if j<len(parts)-1 else "?",font_size=26).move_to(box) for j,(v,box) in enumerate(zip(parts,strip))))\n'
                    f'chart = VGroup(strip,labels,Text("Total: {total}",font_size=32).shift(UP*1.95))'),
                   ('Bracket the known sections and label their subtotal.',
                    'brace = Brace(strip[:-1],DOWN)\n'
                    f'guide = VGroup(brace,Text("Known: {subtotal}",font_size=28).next_to(brace,DOWN))'),
                   f'{total} - {subtotal} = {a}')

    for i, (n, unit) in enumerate(((3,5),(7,10),(4,6),(6,8),(5,3),(8,4),(9,5),(4,12),
                                   (7,6),(5,20),(8,7),(6,3),(9,10),(3,9),(4,25),(7,4))):
        a = n * unit
        data = f'{n} diamonds, each worth {unit}'
        yield _row('pictograph-key', i, data, 'Using a pictograph key', a,
                   ('Display a row of diamond symbols beneath their key.',
                    f'icons = VGroup(*(Square(side_length=.58,color=BLUE,fill_opacity=.65).rotate(PI/4) for j in range({n}))).arrange(RIGHT,buff=.36).shift(UP*.55)\n'
                    f'chart = VGroup(icons,Text("One diamond = {unit}",font_size=30).shift(UP*2))'),
                   ('Write the multiplication beneath the symbols.',
                    f'guide = Text("{n} x {unit}",font_size=34,color=YELLOW).shift(DOWN*.8)'),
                   f'Total = {a}')


def _solve(family, prompt):
    """Parse the question independently of the example tables and diagrams."""
    context, body = prompt.split(': ')
    data, question = body.split('. ')
    if context not in {'Daily ' + name for name in _CONTEXTS}:
        return None
    for template in _QUESTIONS[family]:
        match = re.fullmatch(re.escape(template).replace(r'\{k\}', r'(\d+)'), question)
        if match:
            break
    else:
        return None
    series = r'\d+(?:, \d+)+'
    patterns = {'missing-category': rf'total \d+, all but one group listed \({series}\)',
                'pictograph-key': r'\d+ diamonds, each worth \d+'}
    if not re.fullmatch(patterns.get(family, series), data):
        return None
    nums = list(map(int, re.findall(r'\d+', data)))
    if family == 'middle-value':
        if len(nums) % 2:
            return next(v for v in nums if max(sum(x < v for x in nums),
                                               sum(x > v for x in nums)) <= len(nums)//2)
    elif family == 'most-frequent':
        return next((v for v in nums if all(nums.count(v) > nums.count(w)
                                            for w in nums if w != v)), None)
    elif family == 'data-range':
        return max(abs(x-y) for x in nums for y in nums)
    elif family == 'running-total':
        day = int(match.group(1))
        if 1 <= day <= len(nums):
            return list(accumulate(nums))[day-1]
    elif family == 'missing-category':
        remainder = nums[0]
        for count in nums[1:]:
            remainder -= count
        return remainder if remainder >= 0 else None
    elif family == 'pictograph-key':
        if 1 <= nums[0] <= 9:
            return sum([nums[1]] * nums[0])
    return None


def verify(row):
    """Check the prompt-derived answer and all three spoken lines."""
    try:
        family = row['family']
        expected = _solve(family, row['prompt'])
        if expected is None or row['answer'] != str(expected):
            return False
        beats = row['beats']
        return (isinstance(beats, list) and len(beats) == 3 and
                all(isinstance(beat, tuple) and len(beat) == 3 and
                    all(isinstance(s, str) for s in beat) and
                    6 <= len(beat[1].split()) <= 11 and beat[1] == line.format(expected)
                    for beat, line in zip(beats, _SPEECH[family])) and
                re.search(rf'\b{expected}\b', beats[-1][1]) is not None)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return False
