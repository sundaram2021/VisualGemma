# V6 studio script generator
from fractions import Fraction
from math import gcd

import v5_protocol


def _scene(chapter, headline, kind, data, speech, takeaway):
    return dict(chapter=chapter, headline=headline, kind=kind, data=data,
                speech=speech, takeaway=takeaway)


def _map_shots(op, shots):
    scenes = []
    for i, (kind, data, caption, speech) in enumerate(shots):
        chapter = 'Start' if not i else 'Result' if i == len(shots)-1 else f'Step {i}'
        headline = caption if len(caption) <= 42 else op.capitalize()
        scenes.append(_scene(chapter, headline, kind, data, speech, caption))
    return scenes


def expand(program):
    """Build scenes from the solver's verified director plan."""
    op, args = program['op'], program['args']
    verified, plan = v5_protocol.solve(op, args)
    if verified['trace'] != program['trace']:
        raise ValueError('trace does not match operands')
    shots = plan['shots']
    if op == 'draw' and all(1 <= n <= 5 for n in (args[1], args[3])):
        return _draw(args, shots)
    return _map_shots(op, shots)


_WORDS = 'zero one two three four five six seven eight nine ten'.split()


def _spoken(value):
    if value.denominator == 1:
        return _WORDS[value.numerator]
    unit = ['', '', 'half', 'third', 'quarter', 'fifth', 'sixth', 'seventh',
            'eighth', 'ninth', 'tenth'][value.denominator]
    return _WORDS[value.numerator] + ' ' + unit + ('s' if value.numerator > 1 else '')


def _draw(args, shots):
    a, na, b, nb, first, target, replace = args
    start = {a: na, b: nb}
    other = b if target == a else a
    total = na + nb
    hits = start[target]
    removed_hits = hits - (first == target)
    n, d = (hits, total) if replace else (removed_hits, total-1)
    alt_n, alt_d = (removed_hits, total-1) if replace else (hits, total)
    answer, alternative = Fraction(n, d), Fraction(alt_n, alt_d)
    factor = gcd(n, d)
    w = _WORDS
    mode = shots[2][2]
    alt_mode = 'Without replacement' if replace else 'With replacement'
    scenes = []

    def count(number, singular, plural):
        return w[number] + ' ' + (singular if number == 1 else plural)

    matches = count(n, 'match', 'matches')
    choices = count(d, 'choice', 'choices')

    def beat(chapter, title, kind, data, speech, takeaway):
        scenes.append(_scene(chapter, title, kind, data, speech, takeaway))

    beat('Question', 'What could come next?', 'chain', [first, '?'],
         f'The first draw came up {first}. How likely is it that the second draw will be {target}? '
         'Before you guess, think about what happens to the object you just picked.',
         f'Known first: {first}. Wanted next: {target}.')
    beat('Question', 'Which part is uncertain?', 'cards', ['Known', 'Next draw'],
         'Imagine pausing between the two draws and looking back at the first result. '
         f'We already know it was {first}, so we need no guess about that draw. We only need a probability for what comes next.',
         'Treat the first result as information.')
    beat('Count', 'Meet the two groups', *shots[0][:2],
         f'Go back to the beginning for a moment. Count the objects by color and say each number aloud. '
         f'You should get {w[na]} for {a} and {w[nb]} for {b}, before we set anything aside.',
         f'Start: {na} {a}, {nb} {b}.')
    beat('Count', 'Give every object a place', 'cards', [str(i+1) for i in range(total)],
         'Picture giving each object its own number. Even two objects of the same color would get different numbers. '
         'A fair draw gives each number the same chance, but the colors need not be equally likely.',
         'Count individual objects, even when colors match.')
    beat('Count', 'Find the starting total', 'equation', [f'{na} + {nb} = {total}'],
         f'Now add the sizes of the groups. That gives us {w[na]} plus {w[nb]}, or {w[total]} objects in all. '
         'Write that starting total beside the two color counts so we can check exactly what changes.',
         f'{total} choices before the first draw.')
    beat('Count', 'A first look at probability', 'fraction', [hits, total],
         f'Before either draw, {w[hits]} out of {w[total]} would give us {target}. '
          'Each equal piece represents one possible pick, like a section of a whole bar. The shaded pieces show which picks give the color we want.',
         f'Before either draw: {hits}/{total} for {target}.')
    beat('Update', f'Take out one {first}', *shots[1][:2],
         f'Follow the {first} group as one object leaves it. Its count drops from {w[start[first]]} to {w[start[first]-1]}. '
          f'Add both groups again. We started with {w[total]} objects and now have {w[total-1]} in the bag.',
          f'{first}: {start[first]} - 1 = {start[first]-1}. Total: {total} - 1 = {total-1}.')
    beat('Update', 'Did we take a match?', 'equation',
         [f'{target}: {hits} - {int(first == target)} = {removed_hits}'],
         (f'The color we took out is also the color we want next. So we just set aside a possible match. '
          f'For the moment the count of matches is {w[removed_hits]}.' if first == target else
          f'Look closely at the {target} group. Taking out a {first} object lowers the total but leaves every possible match in place. '
          f'The count of matches is still {w[hits]}.'),
         f'While one is out: {removed_hits} possible matches.')
    beat('Update', mode, *shots[2][:2],
         (f'With replacement means we put the {first} object back before drawing again. '
          'It can even be picked a second time. Both groups now have their original counts again.' if replace else
          f'Without replacement means the {first} object stays out for the next draw. '
          'You can still see it in your mind. But you cannot pick that particular object a second time.'),
         'Return the first object.' if replace else 'Leave the first object out.')
    beat('Build', 'Count all available choices', 'equation',
         [f'{total} - 1' + (' + 1' if replace else '') + f' = {d}'],
         f'How many objects could actually come up next? Start with {w[total]}, subtract one'
         + (', then add one back' if replace else ', and leave it out')
         + f'. That gives us {w[d]} for the bottom number, called the denominator.',
         f'Denominator = {d} available.')
    beat('Build', 'Separate matches from misses', 'bars', [n, d-n],
         f'Read these counts from left to right. The first tells us how many choices give {target}, and the second counts {other}. '
         f'Together they account for every available choice, even if one group has nothing left.',
         f'{n} matches + {d-n} misses = {d}.')
    beat('Build', 'Choose the numerator', 'cards', [target, str(n)],
         'The top number of a fraction is called the numerator. To find it, focus on the target color and ask one question. '
         f'With {choices} available, how many would make us say we got {target}?',
         f'Numerator = {n} matching choices.')
    beat('Build', 'Read the fraction aloud', 'fraction', [n, d],
          f'We started with {w[na]} {a} and {w[nb]} {b}. We drew {first} {mode.lower()}. '
          f'Now {w[n]} out of {w[d]} choices give us {target}. The matches are already part of the total.',
          f'Start: {na} {a}, {nb} {b}. {mode}: {n}/{d}.')
    if n == 0:
        meaning = f'No available object is {target}. Even if we could try every available choice in turn, none would work. That makes the probability zero, which means this result is impossible.'
    elif n == d:
        meaning = f'Every available object is {target}. Whichever one comes up next, we get the color we want. The probability is one, which is how we write certainty.'
    else:
        relation = 'more than' if n > d-n else 'less than' if n < d-n else 'exactly'
        misses = count(d-n, 'miss', 'misses')
        meaning = f'Try pairing each match with a miss. We have {matches} and {misses}. So the matches make up {relation} half of the available choices for this draw.'
    beat('Interpret', 'How likely is that?', 'equation', [f'{target}: {n}', f'{other}: {d-n}'],
         meaning, f'{n} ways to match, {d-n} ways to miss.')
    beat('Interpret', 'Can we simplify?', 'equation', [f'{n}/{d} = {answer}'],
         (f'Divide both numbers by {w[factor]} to get {_spoken(answer)}. We can do that because both numbers divide evenly. '
          'The share stays the same even though the numbers look smaller.' if factor > 1 else
          'Look for a whole number bigger than one that divides both counts evenly. There is no such number here. '
          f'So our answer is already in simplest form, {_spoken(answer)}.'),
         f'Simplest form: {answer}.')
    beat('Check', 'Check by counting the other color', 'fraction', [d-n, d],
         f'Now turn the question around. What chance do we have of getting {other} instead? '
         f'The total stays at {w[d]}, but this time we count every miss and get {w[d-n]} for the top number.',
         f'P(second {other}) = {d-n}/{d}.')
    beat('Check', 'Do both shares fill the whole?', 'equation', [f'{n}/{d} + {d-n}/{d} = {d}/{d} = 1'],
         'Every choice belongs to exactly one of the two colors. Add the top numbers and keep the bottom number fixed. '
         'Getting one whole tells us the two shares fit together with no gap and no overlap.',
         'A match and a miss cover all possibilities.')
    beat('Challenge', 'Change just one rule', 'chain', [first, 'Keep out' if replace else 'Put back', '?'],
         f'Your turn to try a different version. Keep the same starting counts and the same first color, but draw {alt_mode.lower()}. '
         f'Would that make {target} more likely or less likely than under our original rule?',
         f'What if we draw {alt_mode.lower()}?')
    beat('Challenge', 'Pause and write a fraction', 'cards', ['Matches?', 'Total?'],
         'Pause here and write down two numbers before you compare. Which objects can come up under the new rule? '
         f'Circle the ones that would give you {target} and write your fraction.',
         'Use the same rule for both counts.')
    beat('Compare', 'Compare both rules', 'equation',
          [f'{mode}: {n}/{d}', f'{alt_mode}: {alt_n}/{alt_d}'],
          f'For the original rule, we counted {w[n]} out of {w[d]}. '
          f'This time we draw {alt_mode.lower()}. Now we have {w[alt_n]} matches out of {w[alt_d]} choices, giving us {_spoken(alternative)}.',
          f'Compare the chance of {target} under both rules.')
    beat('Compare', 'What drives the difference?', 'equation',
         [f'With: {hits}/{total}', f'Without: {removed_hits}/{total-1}'],
         (f'Leaving out a {first} object removes a match but keeps every miss. '
          'That gives the misses a bigger share of the choices. So drawing without replacement makes a match less likely.' if first == target else
          f'Leaving out a {first} object removes a miss while keeping every match. '
          'The same matches now occupy a bigger share of a smaller total. That makes a match more likely without replacement.'),
         f'The alternative is {"more" if alternative > answer else "less"} likely.')
    beat('Review', 'Return to the original rule', 'chain', [first, 'Put back' if replace else 'Keep out', target],
         f'Back to our actual question, we draw {mode.lower()}. The comparison helped us see why that detail matters. '
         f'Trace the arrows from the known result to our target, with {matches} out of {choices}.',
         f'{mode}: {n}/{d}.')
    beat('Review', 'Teach it back', 'chain', ['Update', 'Count all', 'Find matches'],
         'Imagine explaining this to someone who missed the first minute. Tell them where the first object went. '
         'Then show them how you counted all available objects before picking out the matches.',
         'Both counts must describe the same moment.')
    beat('Answer', f'Chance of {target} next', *shots[3][:2],
         f'Given that {first} came first, the probability of {target} next is {_spoken(answer)}. '
         'For another problem like this, picture the instant before the next draw and count what you can actually pick.',
         f'P(second {target}) = {answer}.')
    return scenes
