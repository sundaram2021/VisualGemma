# Route episode
"""Twenty-four scenes (six chapters x four) for a visual_ops route program.

scenes(program) accepts [start, target, edges], a dict with start/target/
edges, or {'args': [...]}. All facts come from visual_ops.solve('route'):
its settle/relax trace and final path cost. Speech uses short sentences
with every number spelled out; total speech is held to 760-810 words by
adding/removing optional recap sentences.
"""
import re
from decimal import Decimal, InvalidOperation

import visual_ops

_ONES = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight',
         'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen',
         'sixteen', 'seventeen', 'eighteen', 'nineteen']
_TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy',
         'eighty', 'ninety']


def _int_words(n):
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + (' ' + _ONES[n % 10] if n % 10 else '')
    if n < 1000:
        return _ONES[n // 100] + ' hundred' + (', ' + _int_words(n % 100) if n % 100 else '')
    for value, name in ((10 ** 6, 'million'), (10 ** 3, 'thousand')):
        if n >= value:
            return _int_words(n // value) + ' ' + name + (', ' + _int_words(n % value) if n % value else '')
    return str(n)


def spell_number(value):
    """Spelled-out number for speech: 6 -> 'six', 2.5 -> 'two point five'."""
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return str(value)
    sign = 'negative ' if dec < 0 else ''
    dec = abs(dec)
    text = format(dec.normalize(), 'f') if dec else '0'
    whole, dot, frac = text.partition('.')
    words = sign + _int_words(int(whole))
    if dot and frac.strip('0'):
        words += ' point ' + ' '.join(_ONES[int(ch)] for ch in frac)
    return words


num_words = spell_number


def _fmt(value):
    try:
        dec = Decimal(str(value))
        return format(dec.normalize(), 'f') if dec else '0'
    except Exception:
        return str(value)


def _label_speech(label):
    s = str(label).replace('_', ' ').replace('-', ' ')
    return spell_number(s) if re.fullmatch(r'-?\d+(\.\d+)?', s.strip()) else s


def _join_words(items):
    items = list(items)
    if not items:
        return ''
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f'{items[0]} and {items[1]}'
    return ', '.join(items[:-1]) + f', and {items[-1]}'


def _program(program):
    args = program
    if isinstance(program, dict):
        if 'args' in program:
            args = program['args']
        elif 'program' in program:
            args = program['program']
        else:
            args = [program.get('start', program.get('source')),
                    program.get('target', program.get('destination')),
                    program.get('edges', [])]
    if not isinstance(args, (list, tuple)) or len(args) != 3:
        raise ValueError('route program must be [start, target, edges]')
    start, target, edges = args
    if start is None or target is None or not isinstance(edges, (list, tuple)):
        raise ValueError('route program is missing start, target, or edges')
    return start, target, [list(e) for e in edges]


_FILLERS = [
    'A settled distance is final, so that place never needs another visit.',
    'Unknown places wait patiently until a known road gives them a distance.',
    'A dearer note is cleared away as soon as a cheaper route is found.',
    'Route costs are sums, so every road along them must be added carefully.',
    'The nearest known place is the next one to settle, without exception here.',
    'A smaller first step does not guarantee the smallest complete journey total.',
    'One expensive road can make an otherwise short route surprisingly costly overall.',
    'Comparing complete totals is fairer than judging any single road alone.',
    'Tentative distances can improve while their endpoints remain unsettled and open.',
    'The trace records each relaxation so every candidate total can be checked later.',
    'A direct road is merely one candidate among all complete routes available.',
    'Cheap roads joined together can beat one impressive but expensive road.',
    'When a place settles, its cheapest distance has already been fully proved.',
    'Keeping the cheaper note stops older totals misleading the whole search.',
    'Every relaxation adds one road cost to a distance already known safely.',
    'The highlighted route is not chosen by appearance, length, or first impression.',
    'A good guess still needs the settled total before it becomes the answer.',
    'Small costs matter because several small additions can quietly overtake alternatives.',
    'Each settled place closes one question and opens better questions beyond it.',
    'The cheapest finish may begin with a road that looks more expensive.',
]


def scenes(program):
    start_raw, target_raw, edges = _program(program)
    S, T = str(start_raw), str(target_raw)
    trace, _info = visual_ops.solve('route', [start_raw, target_raw, edges])
    diagram = [[str(u), str(v), w] for u, v, w in edges]

    settles, relaxes, path, total = [], [], [], None
    for line in trace:
        m = re.match(r'settle (.+)=([-\d.]+)$', line)
        if m:
            settles.append((m.group(1), m.group(2)))
            continue
        m = re.match(r'relax (.+)->(.+): ([-\d.]+)\+([-\d.]+)=([-\d.]+)$', line)
        if m:
            relaxes.append(tuple(m.groups()))
            continue
        if line.startswith('path='):
            body, _, cost = line[5:].partition(' cost=')
            path = body.split('->') if body else []
            total = cost
    settled_cost = {n: c for n, c in settles}

    def with_dists(path_nodes, extra=None):
        d = {n: settled_cost[n] for n in settled_cost if n in (path_nodes or [])}
        if extra:
            d.update(extra)
        return [diagram, list(path_nodes or []), d]
    settled_nodes = [n for n, _ in settles]
    reachable = bool(path) and total is not None
    if not path:
        path = [S, T] if S == T else []

    adjacency = {}
    direct = {}
    for u, v, w in edges:
        adjacency.setdefault(str(u), []).append((str(v), w))
        adjacency.setdefault(str(v), []).append((str(u), w))
        direct[frozenset((str(u), str(v)))] = w

    def all_paths():
        found = []
        def visit(node, seen, cost, weights):
            if node == T:
                found.append((list(seen), cost, list(weights)))
                return
            for nxt, w in adjacency.get(node, []):
                if nxt in seen:
                    continue
                visit(nxt, seen + [nxt], cost + Decimal(str(w)), weights + [w])
        if S == T:
            return [([S], Decimal(0), [])]
        visit(S, [S], Decimal(0), [])
        found.sort(key=lambda item: (item[1], item[0]))
        return found[:8]

    rivals = all_paths()
    best_path, best_cost, best_weights = (rivals[0] if rivals and reachable
                                          else (path, Decimal(total) if total else None, []))
    if reachable and total is not None:
        best_cost = Decimal(total)
        best_weights = [direct[frozenset((a, b))] for a, b in zip(path, path[1:])
                        if frozenset((a, b)) in direct]
    runner = rivals[1] if len(rivals) > 1 else None

    def incoming(node):
        for u, v, before, w, cand in relaxes:
            if v == node and settled_cost.get(node) == cand:
                return u, before, w, cand
        return None

    def relax_sentence(item):
        u, v, before, w, cand = item
        return (f'From {_label_speech(u)}, reaching {_label_speech(v)} costs '
                f'{spell_number(before)} plus {spell_number(w)}, which equals {spell_number(cand)}.')

    def route_speech(route):
        return ' then '.join(_label_speech(n) for n in route)

    def sum_sentence(weights, cost):
        adds = ' plus '.join(spell_number(w) for w in weights) or 'zero'
        return f'The legs add {adds}, totaling {spell_number(cost)}.'

    work = []

    def add(chapter, headline, kind, data, sents, takeaway, pose='explain', optional=()):
        if kind == 'equation' and isinstance(data, list):
            data = data[:2]
        work.append(dict(chapter=chapter, headline=str(headline), kind=kind, data=data,
                         takeaway=str(takeaway), pose=pose, speaker='Mira',
                         _sents=list(sents), _optional=set(optional)))

    s_talk, t_talk = _label_speech(S), _label_speech(T)
    total_word = spell_number(total) if reachable else 'unknown'

    # ---- chapter 1: The choice (hook, map, start, direct temptation) ------
    add('The choice', f'Which road from {S} to {T}?', 'graph', [diagram, []], [
        f'We need the cheapest route from {s_talk} to {t_talk}.',
        'Look at the little costs on every road before choosing anything.',
        'The route with fewer roads is not always the cheapest route.',
    ], 'Cheapest means lowest total cost', pose='think')
    edge_sents = [f'The road from {_label_speech(u)} to {_label_speech(v)} costs {spell_number(w)}.'
                  for u, v, w in edges]
    map_sents = ['Here is the whole map, with every road cost showing.'] + edge_sents[:3]
    if len(edge_sents) > 3:
        map_sents += ['The remaining roads follow the same rule on the map.']
        add('The choice', 'Every road has a cost', 'graph', [diagram, []], map_sents,
            'Road costs are added along a route', optional=(len(map_sents) - 1,))
    else:
        add('The choice', 'Every road has a cost', 'graph', [diagram, []], map_sents,
            'Road costs are added along a route')
    add('The choice', 'Start known, the rest unknown', 'graph', with_dists([S]), [
        f'Start at {s_talk} with distance zero.',
        'Every other place starts unknown for now.',
        'We only trust distances reached through known places.',
    ], 'Start is settled at zero')
    dw = direct.get(frozenset((S, T)))
    if dw is not None and S != T:
        add('The choice', 'The tempting direct road', 'equation', [f'{S} to {T}: {_fmt(dw)}'], [
            f'The direct road from {s_talk} to {t_talk} costs {spell_number(dw)}.',
            'That cost is a complete candidate route total already.',
            'A detour could still beat it with cheaper roads.',
        ], 'A direct road is only one candidate', pose='think', optional=(2,))
    else:
        add('The choice', 'No direct road here', 'cards', [T], [
            f'There is no single direct road from {s_talk} to {t_talk}.',
            'We must arrive through one or more other places.',
            'So the search builds its routes step by step.',
        ], 'No direct candidate exists', pose='think')

    # ---- chapter 2: First steps -------------------------------------------
    add('First steps', f'Settle {S} at zero', 'graph', with_dists([S]), [
        f'{s_talk} settles first, at zero.',
        'Settling means its best distance is final.',
        'No later route can improve on starting there.',
        'That one fixed number anchors the whole search.',
    ], 'The start settles at zero', optional=(3,))
    from_start = [r for r in relaxes if r[0] == S]
    add('First steps', f'Try every road leaving {S}', 'graph', with_dists([S], {r[1]: r[4] for r in from_start}),
        [relax_sentence(r) for r in from_start[:2]] + [
            'These are first known distances, not final answers yet.'],
        'Relaxing gives each neighbour a candidate', optional=tuple(range(len(from_start[:2]))))
    second = settles[1] if len(settles) > 1 else (S, '0')
    add('First steps', 'The nearest known place is next', 'graph', with_dists(settled_nodes[:2] or [S]), [
        f'After zero, { _label_speech(second[0])} is known at {spell_number(second[1])}.',
        'It is the nearest known place, so it settles next.',
        'That rule keeps every later distance honest.',
    ], 'Nearest known settles first', pose='point', optional=(2,))
    known = {}
    for u, v, b, w, c in from_start:
        if v not in known or Decimal(c) < Decimal(known[v]):
            known[v] = c
    cand_lines = [f'{v}: {c}' for v, c in list(known.items())[:2]] or [f'{S}: 0']
    focus = T if T in known else (next(iter(known), S))
    add('First steps', 'Keep the cheaper note', 'graph', with_dists(settled_nodes[:2], known), [
        'Tentative distances are notes we may improve later.',
        f'A cheaper route to {_label_speech(focus)} replaces its earlier note immediately.',
        'Dearer notes are discarded whenever a cheaper total appears.',
    ], 'Cheaper notes replace dearer ones')

    # ---- chapter 3: Settling in order --------------------------------------
    node2 = settles[1] if len(settles) > 1 else settles[0]
    inc2 = incoming(node2[0])
    sents9 = [f'{_label_speech(node2[0])} settles at {spell_number(node2[1])}.']
    if inc2:
        sents9.append(f'The winning trip there adds {spell_number(inc2[1])} plus {spell_number(inc2[2])}.')
    sents9.append('Once settled, that distance will not change again.')
    add('Settling in order', f'{node2[0]} settles at {_fmt(node2[1])}', 'graph',
        with_dists(settled_nodes[:2]), sents9, 'Settled distances never change', pose='point')
    from2 = [r for r in relaxes if r[0] == node2[0]]
    sents10 = [relax_sentence(r) for r in from2[:2]]
    if not sents10:
        sents10 = [f'No road from {_label_speech(node2[0])} reaches an unsettled place.']
    sents10.append('Every new total is a candidate until its endpoint settles.')
    add('Settling in order', f'Relax onwards from {node2[0]}', 'graph',
        with_dists(settled_nodes[:2], {r[1]: r[4] for r in from2}),
        sents10, 'Relaxing offers new candidate totals', optional=tuple(range(len(from2[:2]))))
    prefix = settled_nodes[:3]
    add('Settling in order', 'The settled order so far', 'graph', with_dists(prefix), [
        f'The settled order so far is {_join_words([_label_speech(n) for n in prefix])}.',
        f"Their final distances are {_join_words([spell_number(settled_cost[n]) for n in prefix])}.",
        'Order matters because each step unlocks the next nearest place.',
    ], 'Settle in order of distance', pose='point', optional=(2,))
    last_two = settles[-2:]
    add('Settling in order', 'Latest settled distances', 'graph', with_dists(settled_nodes), [
        'Settling always takes the nearest remaining known distance.',
        f'The newest settled place is {_label_speech(last_two[-1][0])} at {spell_number(last_two[-1][1])}.',
        'Unsettled places may still receive cheaper notes later.',
    ], 'Nearest remaining known distance settles')

    # ---- chapter 4: Two routes race (comparison) ---------------------------
    add('Two routes race', 'Add every road on each route', 'graph', [diagram, []], [
        'Now add the road costs along each complete route.',
        (f'The cheapest complete route costs {total_word}.' if reachable
         else f'The target {_label_speech(T)} never settles, so no route arrives.'),
        'We compare complete totals, never single roads alone.',
    ], 'Compare complete route totals', pose='point')
    def route_beat(chapter, headline, chosen, closing):
        route, cost, weights = chosen
        line = (' -> '.join(route) + ': ' + ' + '.join(_fmt(w) for w in weights) +
                f' = {_fmt(cost)}') if weights else f"{' -> '.join(route)}: {_fmt(cost)}"
        if weights:
            sents = [f'This route goes {_label_speech(route[0])}' +
                     ''.join(f' to {_label_speech(n)}' for n in route[1:]) +
                     f', and its legs total {spell_number(cost)}.']
        else:
            sents = [f'This route goes {_label_speech(route[0])} and totals {spell_number(cost)}.']
        sents.append(closing)
        add(chapter, headline, 'equation', [line], sents,
            f'Route total {_fmt(cost)}', optional=(1,))
    if rivals and reachable:
        route_beat('Two routes race', 'Route one, added up',
                   (best_path, best_cost, best_weights), 'This total is a real candidate for the answer.')
    elif reachable:
        route_beat('Two routes race', 'The only route, added up',
                   (best_path, best_cost, best_weights), 'This total is the only complete candidate here.')
    else:
        add('Two routes race', 'No route arrives', 'cards', [T], [
            f'No settled road ever reaches {_label_speech(T)} here.',
            'Every known place has settled, yet the target remains unknown.',
            'So there is no complete route total to compare.',
        ], 'Target is unreachable')
    if runner and reachable:
        route_beat('Two routes race', 'A rival route, added up',
                   runner, 'Comparing totals tells us which candidate survives.')
        diff = runner[1] - best_cost
        add('Two routes race', 'The cheaper total wins', 'equation', [
            f"{' -> '.join(best_path)}: {_fmt(best_cost)}",
            f"{' -> '.join(runner[0])}: {_fmt(runner[1])}"], [
            f'The winning total is cheaper by {spell_number(diff)}.',
            'A larger first road can still lead to a smaller finish.',
            'We keep the smallest complete total as our answer.',
        ], f'Best {_fmt(best_cost)} beats {_fmt(runner[1])}', pose='point', optional=(1,))
    elif reachable:
        add('Two routes race', 'One route stands alone', 'equation',
            [f"{' -> '.join(best_path)}: {_fmt(best_cost)}"], [
            'Only one simple route connects start to target here.',
            'So there is no rival complete route to compare against.',
            'Its total still has to be added carefully.',
        ], 'No rival route exists', pose='point')
    else:
        add('Two routes race', 'Nothing left to compare', 'cards', [T], [
            'With no arrival, there is no winning total to crown.',
            'The exhausted search itself is the honest answer here.',
            'Unreachable is a result, not a failure of method.',
        ], 'No winning route')

    # ---- chapter 5: Your turn (quiz, quiz) ---------------------------------
    options = [v for _u, v, _b, _w, _c in (from_start or relaxes) if v != S]
    options = list(dict.fromkeys(options))[:3]
    add('Your turn', 'Quiz: which place settles next?', 'graph', with_dists([S], {r[1]: r[4] for r in from_start}), [
        'Pause and predict which place settles after the start.',
        (f'Choose between {_join_words([_label_speech(o) for o in options])} before reading on.'
         if options else 'Say your choice aloud before reading on.'),
        'Say your choice aloud, then check the settled order.',
    ], 'Predict the next settled place', pose='think')
    add('Your turn', 'Did the nearest place settle?', 'graph', with_dists(settled_nodes[:2] or [S]), [
        f'Yes, {_label_speech(second[0])} settles next at {spell_number(second[1])}.',
        'Nearest known distance settles first, even over tempting shortcuts.',
        'That is why ordering by known distance matters so much.',
    ], 'Nearest known settles next', pose='point', optional=(1,))
    add('Your turn', 'Quiz: what does the best route cost?', 'graph', [diagram, []], [
        f'Now guess the final route cost from {s_talk} to {t_talk}.',
        'Add a promising route slowly and keep your answer ready.',
        'No peeking at the highlighted road will spoil the check.',
    ], 'Guess the final cost', pose='think')
    add('Your turn', 'Check the settled total', 'equation',
        [f"{' -> '.join(best_path)}: {_fmt(best_cost)}"] if reachable else [f'{T}: unreachable'], [
        (f'The best route costs {total_word} in total.' if reachable
         else f'The target {_label_speech(T)} is unreachable from {s_talk}.'),
        'Check that answer against every rival candidate you found.',
        'The solver trace settles this result as final.',
    ], f'Best cost {_fmt(best_cost)}' if reachable else 'Unreachable target')

    # ---- chapter 6: The shortest route (payoff) ----------------------------
    if reachable:
        add('The shortest route', f"{' -> '.join(best_path)} : {_fmt(best_cost)}", 'graph',
            [diagram, list(best_path)], [
            f'Follow the highlighted roads from {s_talk} to {t_talk}.',
            'Each highlighted road was relaxed before its endpoint settled.',
            'Together they form the cheapest complete route.',
        ], f'Best route costs {_fmt(best_cost)}', pose='point')
        leg_line = (' + '.join(_fmt(w) for w in best_weights) + f' = {_fmt(best_cost)}'
                    if best_weights else f'{S}: {_fmt(best_cost)}')
        add('The shortest route', 'Add the legs once more', 'equation', [leg_line], [
            sum_sentence(best_weights, best_cost) if best_weights else f'The route costs {total_word}.',
            'That addition is the final cost, with nothing hidden.',
            'Every leg was settled in the order the trace shows.',
        ], f'Legs add to {_fmt(best_cost)}')
    else:
        add('The shortest route', 'Unreachable', 'graph', [diagram, []], [
            f'No highlighted route can reach {_label_speech(T)} from {s_talk}.',
            'Every reachable place settles, and the target never appears.',
            'Exhausting the search proves the negative answer.',
        ], 'No route reaches the target', pose='point')
        add('The shortest route', 'The exhausted search', 'cards', [T], [
            'The answer is honestly that no route arrives here.',
            'Settling every reachable place was enough to prove it.',
            'A proved impossible route is still a useful result.',
        ], 'Impossible is proved, not guessed')
    add('The shortest route', 'The method in one breath', 'chain', settled_nodes or [S], [
        'Settle the nearest known place each time.',
        'Relax its roads and keep the cheaper note.',
        'Stop when the destination settles at its final distance.',
    ], 'Settle nearest, relax, keep cheaper', pose='point', optional=(2,))
    if reachable:
        add('The shortest route', f"{' -> '.join(best_path)} costs {_fmt(best_cost)}", 'equation', [
            f"Best route: {' -> '.join(best_path)}", f'Total cost: {_fmt(best_cost)}'], [
            f'The shortest route is {route_speech(best_path)}.',
            f'It costs {total_word} from start to finish.',
            'Settle nearest, relax roads, and trust the smallest settled total.',
        ], f'{best_path[0]} to {best_path[-1]} for {_fmt(best_cost)}', pose='point')
    else:
        add('The shortest route', 'No route, honestly proved', 'cards', [f'{T}: unreachable'], [
            f'There is no route from {s_talk} to {t_talk} in this map.',
            'The settled places are all the places a route could use.',
            'That clean negative is this episode\'s real payoff.',
        ], 'Unreachable, proved by settling', pose='point')

    assert len(work) == 24, len(work)

    def total_words():
        return sum(len(sentence.split()) for s in work for sentence in s['_sents'])

    # Trim optional sentences first if a large graph ran long.
    while total_words() > 800:
        trimmed = False
        for s in work:
            for oi in sorted(s['_optional'], reverse=True):
                if oi < len(s['_sents']) and len(s['_sents']) > 2:
                    del s['_sents'][oi]
                    s['_optional'] = {(o - 1 if o > oi else o) for o in s['_optional'] if o != oi}
                    trimmed = True
                    break
            if trimmed:
                break
        if not trimmed:
            break
    while total_words() > 802:
        longest = max(work, key=lambda s: max((len(x.split()) for x in s['_sents']), default=0))
        if len(longest['_sents']) <= 2:
            break
        longest['_sents'].remove(max(longest['_sents'], key=lambda x: len(x.split())))

    # Pad with recap fillers into the 760-810 band (aim ~785).
    spots = [23, 22, 18, 15, 11, 10, 7, 6, 3, 2, 19, 14, 8, 4, 1, 20, 16, 12, 9, 5, 0, 17, 13, 21]
    fi = 0
    while total_words() < 772 and fi < len(_FILLERS) * 3:
        filler = _FILLERS[fi % len(_FILLERS)]
        room = 800 - total_words()
        if len(filler.split()) > room:
            shorts = [f for f in _FILLERS if len(f.split()) <= room]
            if shorts:
                filler = min(shorts, key=len)
            else:
                break
        target_scene = work[spots[fi % len(spots)]]
        target_scene['_sents'].insert(min(1, len(target_scene['_sents'])), filler)
        fi += 1
    if total_words() < 760:  # last-resort short recap sentences
        shorts = ['Keep the cheaper note.', 'Settle nearest first.',
                  'Add every road carefully.', 'Trust settled totals.',
                  'Compare complete totals.', 'Relax each road.']
        i = 0
        while total_words() < 760 and i < 40:
            s = shorts[i % len(shorts)]
            work[spots[i % len(spots)]]['_sents'].insert(1, s)
            i += 1

    out = []
    for s in work:
        out.append(dict(chapter=s['chapter'], headline=s['headline'], kind=s['kind'],
                        data=s['data'], speech=' '.join(s['_sents']), takeaway=s['takeaway'],
                        pose=s['pose'], speaker='Mira'))
    return out


if __name__ == '__main__':
    demo = scenes(['A', 'C', [['A', 'B', 2], ['B', 'C', 4], ['A', 'C', 9]]])
    print(len(demo), 'scenes',
          sum(len(s['speech'].split()) for s in demo), 'words')
