# V4 visual operators
"""Bounded solvers for small JSON lessons. Invalid inputs raise ValueError."""

import re
from decimal import Decimal, localcontext
from fractions import Fraction
from heapq import heappop, heappush


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _items(value, low, high):
    _check(type(value) is list and low <= len(value) <= high, 'invalid list size')
    return value


def _label(value):
    if type(value) is int and -10000 <= value <= 10000:
        return str(value)
    _check(type(value) is str and 1 <= len(value) <= 12 and
           re.fullmatch(r'[\w-]+', value) and value.lower() != 'null', 'invalid label')
    return value


def _number(value):
    _check(type(value) in (int, float) and -10000 <= value <= 10000, 'invalid number')
    number = Decimal(str(value))
    _check(number.as_tuple().exponent >= -4, 'at most four decimal places')
    return number


def _fmt(number):
    return format(number.normalize(), 'f') if number else '0'


def _route(start, target, edges):
    identities = {}

    def vertex(value):
        label = _label(value)
        _check(identities.setdefault(label, value) == value, 'ambiguous vertex label')
        return label

    start, target = vertex(start), vertex(target)
    graph = {start: [], target: []}
    for edge in _items(edges, 0, 20):
        u, v, weight = _items(edge, 3, 3)
        u, v, weight = vertex(u), vertex(v), _number(weight)
        _check(weight >= 0, 'negative weight')
        graph.setdefault(u, []).append((v, weight))
        graph.setdefault(v, []).append((u, weight))
    _check(len(graph) <= 10, 'too many vertices')

    # Heap and best labels use the same ordering: cost, then full path.
    best = {start: (Decimal(0), (start,))}
    queue = [best[start]]
    settled = {}
    trace = [f'start {start}=0 target={target}']
    while queue:
        cost, path = heappop(queue)
        u = path[-1]
        if u in settled:
            continue
        settled[u] = cost
        trace.append(f'settle {u}={_fmt(cost)}')
        if u == target:
            break
        for v, weight in sorted(graph[u]):
            if v in settled:
                continue
            candidate = (cost + weight, path + (v,))
            if v in best and candidate[0] == best[v][0]:
                trace.append(f'tie {v}={_fmt(candidate[0])} via {u}')
            if v not in best or candidate < best[v]:
                best[v] = candidate
                heappush(queue, candidate)
                trace.append(f'relax {u}->{v}: {_fmt(cost)}+{_fmt(weight)}={_fmt(candidate[0])}')

    _check(1 <= len(edges) <= 12 and len(graph) <= 6,'graph too large')
    diagram = [[str(u),str(v),w] for u,v,w in edges]
    shots = [
        ['graph', [diagram, []], f'From {start} to {target}',
         'Start at distance zero and leave every other distance unknown.'],
        ['chain', list(settled), 'Order of settled vertices',
         'Always settle the nearest remaining vertex with a known distance.'],
        ['equation', [f'{u}: {_fmt(settled[u])}' for u in list(settled)[-2:]],
         'Latest settled distances',
         'Add each edge weight and keep the cheaper route when possible.'],
    ]
    if target in settled:
        total, route = best[target]
        # For small graphs show the competing simple paths as well as the optimum.
        if len(graph)<=4:
            choices = []
            def visit(path,cost,terms):
                if path[-1]==target:
                    choices.append((''.join(path),cost,terms))
                    return
                for nxt,w in graph[path[-1]]:
                    if nxt not in path:
                        visit(path+[nxt],cost+w,terms+[_fmt(w)])
            visit([start],Decimal(0),[])
            if 1<=len(choices)<=5 and start!=target:
                choices.sort(key=lambda item:item[1])
                _check(choices[0][1]==total,'route computation mismatch')
                shots=[['graph',[diagram,[]],f'From {start} to {target}',
                        f'Compare paths from {start} to {target} by adding edge weights.']]
                for k in range(0,len(choices),2):
                    group=choices[k:k+2]
                    lines=[p+': '+' + '.join(terms)+' = '+_fmt(cost) if len(terms)>1 else p+': '+_fmt(cost)
                           for p,cost,terms in group]
                    shots.append(['equation',lines,'Route totals',
                                  ' '.join(f'{p} costs {_fmt(cost)}.' for p,cost,_ in group)])
        trace.append(f'path={"->".join(route)} cost={_fmt(total)}')
        shots.append(['graph', [diagram,list(route)], ' → '.join(route)+f' : {_fmt(total)}',
                      f'The highlighted route costs {_fmt(total)}, the minimum.'])
    else:
        trace.append(f'{target} unreachable')
        shots.append(['cards', [target], 'Unreachable',
                      'No reachable vertices remain, so the destination cannot be reached either.'])
    return trace, shots


def _reverse(nodes):
    labels = [_label(node) for node in _items(nodes, 0, 9)] + ['null']
    # Indices preserve node identity even when values repeat. -1 denotes null.
    links = list(range(1, len(nodes))) + [-1]
    previous, current = -1, 0 if nodes else -1
    trace = []
    while current != -1:
        following = links[current]
        trace.append(f'previous={labels[previous]} current={labels[current]} next={labels[following]}')
        links[current] = previous
        trace.append(f'link {labels[current]}->{labels[previous]}')
        previous, current = current, following
    trace.append(f'previous={labels[previous]} current=null next=null')
    result = []
    while previous != -1:
        result.append(labels[previous])
        previous = links[previous]
    result.append('null')
    trace.append('result=' + '->'.join(result))
    if 1 <= len(nodes) <= 4:
        shots = [['chain',labels,'Start: previous = null','Save the successor before flipping each link.']]
        for i,node in enumerate(labels[:-1]):
            shots.append(['chain',labels[:i+1][::-1]+['null'],
                          f'Saved {labels[i+1]}; prev={node}, current={labels[i+1]}',
                          f'Point {node} back and advance to {labels[i+1]}.' if i+1<len(nodes)
                          else f'Point {node} back. The new head is {node}.'])
        if len(nodes)==1:
            shots.append(['chain',result,'One node, unchanged','There is no other link to reverse.'])
        return trace,shots
    return trace, [
        ['chain', labels, 'Initial list',
         'Begin with the previous pointer set to the null value.'],
        ['cards', ['null', labels[0], labels[1] if nodes else 'null'], 'Previous | Current | Next',
         'Save the next pointer before changing any links between nodes.'],
        ['chain', labels[:1] + (['null'] if nodes else []), 'Reversed prefix after at most one step',
         'Point each current node backward, then advance both pointers one step.'],
        ['chain', result, f'New head: {result[0]}',
         'When current reaches null, previous becomes the head of our list.'],
    ]


def _pairs(values):
    return [tuple(map(_number, _items(pair, 2, 2))) for pair in _items(values, 1, 8)]


def _fit(points, lines):
    samples, candidates = _pairs(points), _pairs(lines)
    trace, scores = [], []
    for i, (m, b) in enumerate(candidates, 1):
        total = Decimal(0)
        trace.append(f'L{i} slope={_fmt(m)} intercept={_fmt(b)}')
        for j, (x, y) in enumerate(samples, 1):
            residual = y - (m*x + b)
            square = residual * residual
            total += square
            trace.append(f'L{i} P{j} residual={_fmt(residual)} square={_fmt(square)}')
        scores.append(total)
        trace.append(f'L{i} SSE={_fmt(total)}')
    minimum = min(scores)
    winners = [f'L{i}' for i, score in enumerate(scores, 1) if score == minimum]
    trace.append(f'best={",".join(winners)} SSE={_fmt(minimum)}')
    _check(len(lines)<=2, 'at most two lines')
    shots = []
    for j,(m,b) in enumerate(candidates):
        gaps = [y-m*x-b for x,y in samples]
        predictions = ', '.join(_fmt(m*x+b) for x,y in samples)
        shots.append(['plot',[*lines[j],*points], f'L{j+1}: y={_fmt(m)}x+{_fmt(b)}; predictions {predictions}',
                      'Subtract predicted heights from observed heights.'])
        shots.append(['equation',['Gaps: '+', '.join(map(_fmt,gaps)),
                     'Squares: '+' + '.join(_fmt(g*g) for g in gaps)], f'L{j+1}: SSE = {_fmt(scores[j])}',
                     'Squaring prevents opposite errors from cancelling.'])
    shots.append(['cards',winners,f'Minimum SSE = {_fmt(minimum)}','The smallest squared sum gives the best fit.'])
    return trace, shots


def _draw(a, na, b, nb, first, desired, replace):
    for color in (a, b, first, desired):
        _check(type(color) is str and 1 <= len(color) <= 12 and color.isalpha(), 'invalid color')
    _check(a != b and first in (a, b) and desired in (a, b), 'unknown or duplicate color')
    _check(all(type(n) is int and 0 <= n <= 10000 for n in (na, nb)), 'invalid count')
    _check(type(replace) is bool, 'replacement must be boolean')
    counts = {a: na, b: nb}
    _check(counts[first] > 0, 'impossible first draw')
    counts[first] -= 1
    removed = counts.copy()
    if replace:
        counts[first] += 1
    good, total = counts[desired], sum(counts.values())
    _check(total > 0, 'no second draw')
    ratio = f'{good}/{total}'
    answer = str(Fraction(good, total))
    trace = [f'initial {a}={na} {b}={nb}', f'first={first} replacement={replace}',
             f'remaining {a}={counts[a]} {b}={counts[b]}', f'P(second={desired})={ratio}={answer}']

    def inventory(state, caption, speech):
        palette = ('red', 'blue', 'green', 'yellow', 'orange', 'purple', 'white')
        if a in palette and b in palette and 0 < sum(state.values()) <= 10:
            return ['dots', [a]*state[a] + [b]*state[b], caption, speech]
        return ['equation', [f'{k}: {n}' for k, n in state.items()], caption, speech]

    return trace, [
        inventory({a: na, b: nb}, 'Initial counts',
                  'Count how many objects of each color are initially available.'),
        inventory(removed, f'First draw: {first}',
                  'Take out one object of the known first draw color.'),
        inventory(counts, 'With replacement' if replace else 'Without replacement',
                  'Return that object before counting the choices for the second draw.' if replace else
                  'Keep that object aside while counting choices for the second draw.'),
        ['equation', [f'P(second {desired}) = {ratio}', f'Result = {answer}'],
         f'Favorable: {good} of {total}',
         'Divide the desired color count by the total number now available.'],
    ]


_SOLVERS = {'route': (3, _route), 'reverse': (1, _reverse), 'fit': (2, _fit), 'draw': (7, _draw)}
OPS = set(_SOLVERS)


def solve(op, args):
    _check(type(op) is str and len(op) <= 7 and op in _SOLVERS, 'unknown operation')
    size, solver = _SOLVERS[op]
    # Squaring a residual can require 16 fractional and 17 integer digits.
    with localcontext() as context:
        context.prec = 36
        trace, shots = solver(*_items(args, size, size))
    return trace, {'title': op.capitalize(), 'shots': shots}
