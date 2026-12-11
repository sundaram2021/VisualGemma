"""Build reproducible, original scene examples with deterministic answer traces."""
import argparse
from fractions import Fraction
from pathlib import Path
import random
import string

from pipeline import read_jsonl, write_jsonl

TRACE_CODE = '''from manim import *


class Lesson(Scene):
    def construct(self):
        title, steps = LESSON
        heading = Text(title, font_size=43).to_edge(UP)
        self.play(FadeIn(heading), run_time=0.65)
        board = None
        for values, active, caption in steps:
            cards = VGroup()
            for index, value in enumerate(values):
                color = YELLOW if index in active else BLUE
                box = RoundedRectangle(width=0.95, height=0.78, corner_radius=0.1,
                                       color=color, fill_opacity=0.15)
                item = Text(str(value), font_size=25).move_to(box)
                cards.add(VGroup(box, item))
            cards.arrange(RIGHT, buff=0.12)
            if cards.width > 11:
                cards.scale_to_fit_width(11)
            label = Text(caption, font_size=30).move_to(DOWN * 1.65)
            if label.width > 12:
                label.scale_to_fit_width(12)
            next_board = VGroup(cards, label)
            animation = FadeIn(next_board) if board is None else ReplacementTransform(board, next_board)
            self.play(animation, run_time=0.55)
            self.wait((14.35 / len(steps)) - 0.55)
            board = next_board
'''

VECTOR_CODE = '''from manim import *


class Lesson(Scene):
    def construct(self):
        mode, first, second, end, caption = LESSON
        grid = NumberPlane(x_range=[-5, 5, 1], y_range=[-5, 5, 1],
                           x_length=5.3, y_length=5.3).shift(DOWN * 0.2)
        ticks = VGroup()
        for n in (-4, -2, 2, 4):
            ticks.add(Text(str(n), font_size=16).next_to(grid.c2p(n, 0), DOWN, buff=0.07))
            ticks.add(Text(str(n), font_size=16).next_to(grid.c2p(0, n), LEFT, buff=0.07))
        heading = Text(mode, font_size=43).to_edge(UP)
        self.play(FadeIn(VGroup(grid, ticks, heading)), run_time=0.7)
        start = grid.c2p(0, 0)
        original = Arrow(start, grid.c2p(*first), buff=0, color=BLUE)
        addition = mode == "Tip-to-tail vector addition"
        if addition:
            comparison = Arrow(start, grid.c2p(*second), buff=0, color=YELLOW)
            self.play(GrowArrow(original), GrowArrow(comparison), run_time=0.8)
            self.wait(2.3)
            shifted = comparison.copy().shift(grid.c2p(*first) - start)
            self.play(TransformFromCopy(comparison, shifted), run_time=1)
        else:
            self.play(GrowArrow(original), run_time=0.8)
            self.wait(3.3)
        result = Arrow(start, grid.c2p(*end), buff=0, color=GREEN)
        label = Text(caption, font_size=24).to_edge(DOWN)
        self.wait(1.5)
        self.play(GrowArrow(result), Write(label), run_time=0.9)
        self.wait(7.8)
'''

CIRCLE_CODE = '''from manim import *


class Lesson(Scene):
    def construct(self):
        title, steps = LESSON
        heading = Text(title, font_size=40).to_edge(DOWN)
        self.play(FadeIn(heading), run_time=0.6)
        board = None
        for values, active, caption in steps:
            items = VGroup()
            for index, value in enumerate(values):
                filled = index in active
                dot = Circle(radius=0.34, color=YELLOW if filled else GREY,
                             fill_color=YELLOW if filled else BLACK,
                             fill_opacity=0.85 if filled else 0.25)
                label = Text(str(value), font_size=24)
                index_label = Text(str(index), font_size=17).next_to(dot, DOWN, buff=0.06)
                items.add(VGroup(dot, label.move_to(dot), index_label))
            items.arrange(RIGHT, buff=0.18)
            if items.width > 11.5:
                items.scale_to_fit_width(11.5)
            banner = Text(caption, font_size=29).to_edge(UP)
            if banner.width > 12.5:
                banner.scale_to_fit_width(12.5)
            next_board = VGroup(items.move_to(UP * 0.35), banner)
            animation = FadeIn(next_board) if board is None else ReplacementTransform(board, next_board)
            self.play(animation, run_time=0.55)
            self.wait((14.35 / len(steps)) - 0.55)
            board = next_board
'''

SEARCH = [
    ([1, 4, 7, 10, 14, 18, 22], 13), ([3, 8, 11, 20, 27, 31], 3),
    ([-9, -5, 0, 2, 8, 12], 12), ([0, 2, 4, 6, 8, 10, 12], 6),
    ([2, 6, 9, 12, 17, 21], 1), ([-8, -3, 1, 4, 9], 11),
    ([1, 2, 4, 8, 16, 32, 64], 16), ([10, 15, 21, 28, 36, 45], 15),
    ([4, 9, 13, 17, 22, 27, 31], 17), ([-3, 0, 5, 9, 14, 20], 0),
    ([1, 3, 6, 10, 15, 21, 28], 29), ([2, 4, 8, 16, 32, 64], 8),
    ([10, 12, 15, 19, 23], 23), ([-8, -4, -1, 3, 7, 12, 18], -5),
    ([5, 11, 17, 23, 29], 5), ([0, 2, 4, 6, 8, 10], 7),
]
VECTORS = [
    ((3, 1), (-1, 2)), ((1, 2), (2, -3)), ((-2, 1), (1, 2)), ((1, -2), (-2, -1)),
    ((-1, -1), (-2, 2)), ((-2, 2), (3, 0)), ((0, 3), (-2, 0)), ((-3, 0), (0, -2)),
    ((2, 3), (1, -1)), ((-3, 2), (2, 2)), ((0, -2), (3, 1)), ((4, -1), (-2, -2)),
    ((-1, 3), (-2, -1)), ((3, 0), (0, 3)), ((1, 1), (2, 2)), ((-2, -2), (1, 3)),
]
TRANSFORMS = [
    ((2, 1), ((-1, 0), (0, 1))), ((-2, 1), ((1, 0), (0, -1))),
    ((1, -2), ((0, -1), (1, 0))), ((-2, -1), ((0, 1), (-1, 0))),
    ((-1, 2), ((2, 0), (0, 1))), ((1, -2), ((1, 0), (0, 2))),
    ((1, 2), ((1, 1), (0, 1))), ((-1, 2), ((1, 0), (1, 1))),
    ((2, 2), ((0, 1), (-1, 0))), ((1, 3), ((1, 0), (0, -1))),
    ((-1, -1), ((2, 0), (0, 2))), ((3, -1), ((1, 1), (0, 1))),
    ((0, 2), ((1, 0), (1, 1))), ((-3, 1), ((0, -1), (1, 0))),
    ((2, -2), ((-1, 0), (0, -1))), ((1, 0), ((2, 1), (1, 1))),
]
OPERATIONS = [
    ("+A +B - +C -", "+C +E - +J -"),
    ("+P +Q +R - -", "+N +R +X - -"),
    ("+X - +Y +Z -", "+R - +K +J -"),
    ("+M +N - - +R", "+U +V - - +Y"),
    ("+A +B +C - +D", "+L +M +N - +P"),
    ("+R +S - +T +U", "+A +H - +L +S"),
    ("+E +F - +G +H -", "+D +I - +F +C -"),
    ("+J +K +L - - -", "+B +G +P - - -"),
    ("+A +B +C - +D -", "+A +B - +C +D -"),
    ("+X +Y - - +Z", "+X - +Y - +Z"),
    ("+P - +Q +R -", "+P +Q - - +R"),
    ("+M +N +O - -", "+N - +M +O -"),
    ("+D +E - +F +G -", "+D +E +F - - +G"),
    ("+H - +I +J - -", "+H +I - +J -"),
    ("+K +L +M - +N -", "+K +L - +M - +N"),
    ("+R +S +T - - +U", "+R - +S - +T +U"),
]
FREQUENCIES = ["THTHHH", "HHTTTT", "HTHTTTHH", "TTTHHH", "HHHHTTHH", "TTTHTT", "THHHTT", "HHHTHTTH",
               "HTHTHT", "TTHTHH", "HHHHTT", "HTTTTH", "THTHTH", "HHHHHH", "TTTTHT", "HTHHHT"]
INSERTIONS = [
    [1, 4, 7, 3], [2, 5, 8, 0], [-4, -1, 2, -2], [1, 3, 6, 8],
    [2, 2, 7, 2], [3, 6, 9, 6], [-3, 1, 2, -5], [3, 7, 10, 11],
    [5, 8, 9, 7], [0, 2, 4, 1], [-1, 3, 6, 3], [2, 4, 6, 8, 5],
    [1, 1, 3, 2], [-6, -2, 0, -4], [3, 5, 7, 9, 9], [0, 1, 2, 3],
]
MEANS = [[2, 4, 6], [1, 3, 8], [-3, 1, 2], [3, 3, 3, 7], [1, 1, 2, 8], [-6, -2, 1], [4, 7, 10], [0, 1, 2, 2],
         [5, 5, 10], [2, 3], [7, 1, 4, 4], [-4, 4], [1, 2, 3, 4], [10, -5, 5], [3, 3, 3], [8, 2, 6, 4]]
# Alternate-template cases for the families the v0 judge starved. Fresh inputs
# (not repeats of the v0 prompts) rendered with CIRCLE_CODE so the model sees
# the same concepts in a second visual language.
SEARCH_ALT = [
    ([2, 5, 9, 13, 18, 24, 30], 24), ([-6, -2, 1, 5, 9, 14], -2),
    ([3, 6, 10, 15, 21, 28], 10), ([0, 4, 7, 11, 16, 20, 25], 99),
    ([6, 9, 12, 18, 21, 26], 21), ([1, 4, 7, 10, 13], 2),
    ([-5, -1, 2, 6, 10, 14], 14), ([3, 8, 13, 18, 23, 28, 33], 18),
]
OPERATIONS_ALT = [
    ("+D +E +F - -", "+D - +E +F -"),
    ("+G +H - +I -", "+G +H +I - -"),
    ("+A - +B +C -", "+B +C +D - +E"),
    ("+K +L +M - +N", "+K - +L - +M"),
    ("+P +Q - +R -", "+P - +Q - +R"),
    ("+A +B - - +C", "+A +B +C - -"),
    ("+X - +Y +Z -", "+X +Y - - +Z"),
    ("+M +N - +O +P -", "+M - +N +O -"),
]
INSERTIONS_ALT = [
    [2, 5, 7, 1], [0, 3, 6, 4], [-5, -1, 2, -3], [4, 6, 9, 6],
    [1, 4, 6, 5], [2, 3, 9, 8], [-3, 0, 2, -1], [4, 5, 7, 6],
]


def binary(values, target):
    low, high = 0, len(values) - 1
    steps, expected = [], []
    while low <= high:
        mid = (low + high) // 2
        value = values[mid]
        expected.append(f"Index {mid} holds {value}.")
        decision = "found" if value == target else ("keep right" if target > value else "keep left")
        steps.append((values, [mid], f"Active {low} to {high} | index {mid}: {value} | {decision}"))
        if value == target:
            break
        if target > value:
            low = mid + 1
        else:
            high = mid - 1
    if low > high:
        steps.append((values, [], f"Interval empty | {target} is absent"))
    return (
        f"Animate binary search for {target} in {values}. Use zero-based indices and the lower midpoint.",
        " ".join([f"Search for {target}.", *expected, steps[-1][2].replace("|", ".")]),
        ("Binary search", steps), expected + [steps[-1][2]], TRACE_CODE,
    )


def stack_or_queue(expression, queue):
    state, steps, removed = [], [], []
    structure = "Queue" if queue else "Stack"
    for operation in expression.split():
        if operation[0] == "+":
            label = "Enqueue" if queue else "Push"
            state.append(operation[1])
            description = f"{label} {operation[1]}"
            active = [len(state) - 1]
        else:
            value = state.pop(0 if queue else -1)
            removed.append(value)
            description = f"{'Dequeue' if queue else 'Pop'} returns {value}"
            active = [0 if queue else len(state) - 1] if state else []
        steps.append((state.copy() or ["empty"], active, description))
    final = ", ".join(state) or "empty"
    order = "front to back" if queue else "bottom to top"
    return (
        f"Animate an initially empty {structure.lower()} for {expression}. A plus adds the item and a minus removes one. Show the state {order} and each returned value.",
        f"Read the {structure.lower()} {order}, from left to right. Removals return {', then '.join(removed)}. Final state: {final}.",
        (f"{structure} | {order}", steps),
        [f"Removal order: {', '.join(removed)}", f"Final state {order}: {final}"], TRACE_CODE,
    )


def frequency(sequence):
    count = len(sequence) // 2
    short, long = sequence[:count], sequence
    a, b = short.count("H"), long.count("H")
    return (
        f"Animate the observed fraction of heads in {' '.join(long)} after {count} flips and after all {len(long)} flips.",
        f"After {count} flips, {a} are heads. After {len(long)} flips, {b} are heads. Each fraction divides the heads count by the flips observed so far.",
        ("Observed heads", [
            (list(short), [i for i, flip in enumerate(short) if flip == "H"], f"{a} / {count} heads"),
            (list(long), [i for i, flip in enumerate(long) if flip == "H"], f"{b} / {len(long)} heads"),
        ]),
        [f"First checkpoint {a}/{count}", f"Final checkpoint {b}/{len(long)}"], TRACE_CODE,
    )


def vector(first, second, matrix=None):
    if matrix:
        end = tuple(sum(a * b for a, b in zip(first, row, strict=True)) for row in matrix)
        title = "Matrix transforms a vector"
        prompt = f"Animate the action of matrix {matrix} on vector {first}. Plot the original vector and the transformed vector from the origin."
        narration = f"The blue arrow ends at {first}. Each matrix row gives one new component. The transformed green arrow ends at {end}."
        caption = f"{first} maps to {end}"
        checks = [f"Original endpoint {first}", f"Transformed endpoint {end}"]
    else:
        end = tuple(a + b for a, b in zip(first, second, strict=True))
        title = "Tip-to-tail vector addition"
        prompt = f"Animate tip-to-tail addition of vectors {first} and {second}. Keep the original second vector visible as you translate its copy."
        narration = f"The yellow vector keeps its direction and length when copied to {first}. Its translated tip is {end}. The green sum points there from the origin."
        caption = f"{first} + {second} = {end}"
        checks = [f"Copy tail {first} and translated tip {end}", f"Sum endpoint {end}"]
    return prompt, narration, (title, first, second, end, caption), checks, VECTOR_CODE


def insertion(values):
    prefix, key = values[:-1], values[-1]
    # Insert after equal values to show stable insertion.
    index = sum(value <= key for value in prefix)
    result = prefix[:index] + [key] + prefix[index:]
    shifts = len(prefix) - index
    return (
        f"Animate stable insertion of the final element in {values} into the already sorted prefix. Explain where equal keys stay.",
        f"The last value is {key}. Move past larger values only. Equal keys keep their original order. Insert at zero-based index {index}.",
        ("Stable insertion into a sorted prefix", [
            (values, [len(prefix)], f"Take key {key} from the final slot"),
            (prefix + ["?"], list(range(index, len(prefix))), f"Shift {shifts} larger values right"),
            (result, [index], f"Insert {key} at index {index}"),
        ]),
        [f"Result {result}", f"Shift count {shifts}", f"New index {index}"], TRACE_CODE,
    )


def mean(values):
    total = sum(values)
    answer = Fraction(total, len(values))
    return (
        f"Animate computing the arithmetic mean of {values}. Show the sum, the count, and the exact mean.",
        f"Add the values to get {total}. There are {len(values)} values. Divide the total by the count. The exact mean is {answer}.",
        ("Arithmetic mean", [
            (values, list(range(len(values))), f"The sum is {total}"),
            ([total, len(values)], [0, 1], f"Divide sum {total} by count {len(values)}"),
            ([str(answer)], [0], f"Exact mean: {answer}"),
        ]),
        [f"Sum {total}, count {len(values)}, exact mean {answer}"], TRACE_CODE,
    )


def _adjacency(edges):
    graph = {}
    for a, b in edges:
        graph.setdefault(a, []).append(b)
        graph.setdefault(b, []).append(a)
    return graph


def traversal(edges, start, bfs):
    kind = "breadth-first" if bfs else "depth-first"
    graph = _adjacency(edges)
    order, distance, steps = [start], {start: 0}, []
    steps.append(([start], [0], f"Start at {start} (distance 0)"))
    if bfs:
        queue = [start]
        while queue:
            node = queue.pop(0)
            for nxt in graph.get(node, []):
                if nxt not in distance:
                    distance[nxt] = distance[node] + 1
                    order.append(nxt)
                    steps.append((list(order), [len(order) - 1],
                                  f"Discover {nxt} (distance {distance[nxt]})"))
                    queue.append(nxt)
    else:
        def visit(node):
            for nxt in graph.get(node, []):
                if nxt not in distance:
                    distance[nxt] = distance[node] + 1
                    order.append(nxt)
                    steps.append((list(order), [len(order) - 1], f"Visit {nxt}"))
                    visit(nxt)
        visit(start)
    edge_text = ", ".join(f"{a}-{b}" for a, b in edges)
    order_text = ", ".join(order)
    return (
        f"Animate {kind} traversal starting at {start} on the undirected graph with edges {edge_text}.",
        f"Discovery order: {order_text}.",
        (f"{'Breadth-first' if bfs else 'Depth-first'} traversal | start {start}", steps),
        [f"Discovery order: {order_text}", f"Last discovered: {order[-1]} at distance {distance[order[-1]]}"],
        TRACE_CODE,
    )


def selection_sort(values):
    state = list(values)
    steps, fixed = [], []
    for i in range(3):
        j = min(range(i, len(state)), key=lambda t: state[t])
        state[i], state[j] = state[j], state[i]
        fixed.append(state[i])
        steps.append((list(state), [i], f"Pass {i + 1}: minimum {state[i]} fixed at index {i}"))
    return (
        f"Animate the first three passes of selection sort on {values}. Each pass fixes the minimum of the unsorted remainder at the next index.",
        f"After three passes the fixed prefix is {fixed}.",
        ("Selection sort | first three passes", steps),
        [f"Pass 3 fixes {fixed[2]} at index 2"],
        TRACE_CODE,
    )


def dot_product(first, second):
    products = [a * b for a, b in zip(first, second)]
    total = sum(products)
    return (
        f"Animate the dot product of vectors {first} and {second}.",
        f"Multiply corresponding components and add them. The dot product is {total}.",
        ("Dot product", [
            ([str(p) for p in products], list(range(len(products))), "Component products"),
            ([total], [0], f"Sum = {total}"),
        ]),
        [f"Dot product = {total}"],
        TRACE_CODE,
    )


def gradient_descent(target, start):
    w = Fraction(start)
    values, steps = [str(w)], [(str(w), f"w0 = {w}")]
    for i in range(1, 4):
        w = w - Fraction(1, 4) * 2 * (w - target)
        values.append(str(w))
        steps.append((str(w), f"w{i} = {w}"))
    return (
        f"Animate gradient descent on loss (w - {target})^2 starting at w = {start} with learning rate 1/4. The gradient of the loss is 2(w - {target}).",
        f"Start at {start}. Each step halves the remaining distance to {target}. After three steps w is {w}.",
        ("Gradient descent", [([v], [0], caption) for v, caption in steps]),
        [f"After three steps w = {w}"],
        TRACE_CODE,
    )


def composition(offset, multiplier, inputs):
    after_f = [x + offset for x in inputs]
    after_g = [multiplier * x for x in after_f]
    return (
        f"Animate the composition g(f(x)) for inputs {inputs}, where f(x) = x + {offset} and g(x) = {multiplier}x. Apply f first, then g.",
        f"Apply f first, then g. Final outputs: {after_g}.",
        ("Function composition", [
            (list(inputs), list(range(len(inputs))), "Inputs"),
            (after_f, list(range(len(after_f))), f"Apply inner f(x) = x + {offset}"),
            (after_g, list(range(len(after_g))), f"Apply outer g(x) = {multiplier}x"),
        ]),
        [f"Final outputs: {after_g}"],
        TRACE_CODE,
    )


BFS_CASES = [
    ([("A", "B"), ("A", "C"), ("B", "D"), ("B", "E"), ("C", "F")], "A"),
    ([("S", "A"), ("S", "B"), ("A", "C"), ("B", "C"), ("C", "D")], "S"),
    ([("A", "B"), ("B", "C"), ("B", "D"), ("D", "E")], "A"),
    ([("X", "Y"), ("X", "Z"), ("Y", "W"), ("Z", "W")], "X"),
    ([("A", "B"), ("C", "D"), ("B", "C"), ("D", "E")], "A"),
    ([("M", "N"), ("M", "O"), ("N", "P"), ("O", "P"), ("P", "Q")], "M"),
    ([("A", "C"), ("A", "D"), ("C", "E"), ("D", "F"), ("E", "F")], "A"),
    ([("S", "T"), ("T", "U"), ("T", "V"), ("U", "W")], "S"),
    ([("A", "B"), ("A", "D"), ("B", "C"), ("D", "E"), ("C", "F")], "A"),
    ([("R", "S"), ("R", "T"), ("S", "U"), ("T", "V")], "R"),
    ([("A", "E"), ("E", "B"), ("B", "C"), ("E", "D")], "A"),
    ([("M", "N"), ("N", "O"), ("M", "P"), ("P", "Q")], "M"),
    ([("S", "A"), ("A", "B"), ("A", "C"), ("B", "D")], "S"),
    ([("X", "A"), ("A", "B"), ("X", "C"), ("B", "D"), ("C", "D")], "X"),
    ([("A", "B"), ("B", "C"), ("C", "D"), ("D", "E"), ("E", "F")], "A"),
    ([("P", "Q"), ("Q", "R"), ("P", "S"), ("R", "T")], "P"),
]
DFS_CASES = [
    ([("A", "B"), ("B", "C"), ("B", "D"), ("D", "E")], "A"),
    ([("A", "B"), ("A", "C"), ("B", "D"), ("C", "E")], "A"),
    ([("S", "A"), ("A", "B"), ("A", "C"), ("C", "D")], "S"),
    ([("X", "Y"), ("Y", "Z"), ("X", "W"), ("W", "V")], "X"),
    ([("A", "B"), ("B", "C"), ("C", "D"), ("B", "E")], "A"),
    ([("M", "N"), ("N", "O"), ("N", "P"), ("O", "Q")], "M"),
    ([("A", "D"), ("D", "B"), ("B", "C"), ("D", "E")], "A"),
    ([("S", "T"), ("T", "V"), ("V", "U"), ("T", "W")], "S"),
    ([("A", "E"), ("E", "D"), ("D", "C"), ("C", "B")], "A"),
    ([("R", "T"), ("T", "S"), ("S", "U")], "R"),
    ([("M", "P"), ("P", "Q"), ("Q", "N"), ("N", "O")], "M"),
    ([("S", "C"), ("C", "B"), ("B", "A"), ("C", "D")], "S"),
    ([("X", "C"), ("C", "D"), ("D", "B"), ("B", "A")], "X"),
    ([("A", "B"), ("B", "F"), ("F", "E"), ("E", "D"), ("D", "C")], "A"),
    ([("P", "S"), ("S", "R"), ("R", "Q"), ("Q", "T")], "P"),
    ([("A", "D"), ("D", "E"), ("E", "F"), ("F", "B"), ("B", "C")], "A"),
]
BFS_ALT = [
    ([("A", "B"), ("B", "C"), ("A", "D"), ("C", "E")], "A"),
    ([("P", "Q"), ("P", "R"), ("Q", "S"), ("R", "S"), ("S", "T")], "P"),
    ([("A", "B"), ("B", "D"), ("B", "C"), ("D", "E")], "A"),
    ([("K", "L"), ("K", "M"), ("L", "N"), ("M", "N")], "K"),
    ([("A", "D"), ("D", "B"), ("B", "E"), ("A", "C")], "A"),
    ([("P", "S"), ("S", "R"), ("P", "Q"), ("R", "T")], "P"),
    ([("A", "B"), ("B", "C"), ("D", "E"), ("C", "D")], "A"),
    ([("K", "N"), ("N", "M"), ("K", "L")], "K"),
]
DFS_ALT = [
    ([("A", "C"), ("C", "B"), ("B", "D")], "A"),
    ([("P", "R"), ("R", "Q"), ("Q", "S")], "P"),
    ([("A", "B"), ("B", "E"), ("B", "C"), ("E", "D")], "A"),
    ([("K", "M"), ("M", "L"), ("L", "N")], "K"),
    ([("A", "D"), ("D", "C"), ("C", "B"), ("A", "E")], "A"),
    ([("P", "Q"), ("Q", "R"), ("P", "S")], "P"),
    ([("A", "B"), ("B", "C"), ("C", "F"), ("F", "E")], "A"),
    ([("K", "L"), ("L", "M"), ("K", "N")], "K"),
]
SELECTION_CASES = [
    [5, 2, 8, 1, 9], [3, 9, 4, 7, 2], [-2, 5, 0, 3, -7],
    [6, 1, 4, 8, 3], [9, 7, 2, 6, 1], [4, -3, 8, 2, 5],
    [7, 3, 9, 1, 6], [2, 8, 5, 0, 4],
    [4, 9, 2, 7, 5], [6, 3, 8, 1, 4], [-1, 6, 2, 8, 0],
    [9, 4, 7, 3, 6], [5, 1, 8, 2, 7], [3, 8, 4, 9, 2],
]
SELECTION_ALT = [[8, 2, 6, 3, 5], [1, 9, 4, 7, 3], [5, -1, 6, 2, 8], [3, 7, 1, 9, 4],
                 [6, 2, 9, 4, 7], [0, 5, 3, 8, 1], [7, 4, 9, 2, 6], [2, 9, 5, 1, 8]]
DOT_ALT = [((2, 1, 2), (3, -2, 1)), ((0, 3, 1), (4, 0, 5)), ((-2, 1, 3), (1, 4, -2)), ((4, 2, -1), (0, 3, 2))]
DOT_CASES = [
    ((1, 2, 3), (4, 5, 6)), ((2, 0, -1), (3, 5, 2)), ((1, -1, 2), (2, 3, -4)),
    ((3, 1, 0), (-2, 5, 7)), ((0, 4, -2), (5, -3, 1)), ((-1, 2, 2), (3, 0, -5)),
    ((2, 2, 2), (1, 1, 1)), ((5, -2, 1), (1, 4, -3)),
    ((1, 0, 4), (2, 5, -1)), ((3, -3, 2), (1, 2, 0)), ((2, 5, -2), (4, 1, 3)),
    ((0, 1, -1), (6, -2, 4)), ((4, 4, 1), (-1, 2, 3)), ((-3, 0, 2), (2, 3, -1)),
    ((6, -1, 0), (1, 3, 5)), ((2, -4, 3), (5, 1, -2)),
]
GRADIENT_CASES = [(3, -1), (2, 6), (0, 4), (-2, 2), (5, 1), (1, -3), (4, -4), (-1, 3),
                  (4, 0), (-3, 5), (2, -6), (6, 2), (0, -5), (-4, -1), (3, 7), (1, 9)]
GRADIENT_ALT = [(5, -3), (-2, 4), (2, 10), (0, 7)]
COMPOSITION_CASES = [
    (2, 3, [0, 1, 2]), (-1, 2, [1, 2, 3]), (3, -1, [0, 2, 4]), (1, 4, [-1, 0, 1]),
    (-2, 2, [2, 3, 4]), (4, 2, [0, 1, -1]), (1, -2, [3, 1, 0]), (-3, 3, [1, 2, -1]),
    (5, 1, [0, 1, 3]), (-4, -2, [1, 0, 2]), (2, 5, [-2, 1, 0]), (0, 3, [4, -1, 2]),
    (3, 2, [5, 6, 7]), (-1, -3, [0, 2, 1]), (6, -1, [2, 4, 6]), (1, 1, [-3, 0, 3]),
]
COMPOSITION_ALT = [(3, -2, [1, 2, 4]), (-2, 4, [0, 3, 1]), (1, -1, [5, -2, 0]), (4, 3, [-1, 2, 3])]


def _bulk_search(rng):
    values = sorted(rng.sample(range(-20, 65), rng.randint(5, 8)))
    target = rng.choice(values) if rng.random() < 0.7 else rng.randint(-10, 70)
    return values, target


def _bulk_ops(rng):
    ops, count = [], 0
    for _ in range(rng.randint(5, 7)):
        if count and rng.random() < 0.4:
            ops.append("-")
            count -= 1
        else:
            ops.append("+" + rng.choice(string.ascii_uppercase))
            count += 1
    while not count:
        ops.append("+" + rng.choice(string.ascii_uppercase))
        count += 1
    return " ".join(ops)


def _bulk_graph(rng):
    nodes = ["A", "B", "C", "D", "E", "F"][: rng.randint(4, 6)]
    edges = []
    for node in nodes[1:]:
        edges.append((rng.choice(nodes[: nodes.index(node)]), node))
    for _ in range(rng.randint(0, 2)):
        a, b = rng.sample(nodes, 2)
        edge = tuple(sorted((a, b)))
        if edge not in edges and edge[::-1] not in edges:
            edges.append(edge)
    rng.shuffle(edges)
    return edges, nodes[0]


_SIMPLE_MATRICES = [
    ((0, 1), (-1, 0)), ((0, -1), (1, 0)), ((1, 0), (0, -1)), ((-1, 0), (0, 1)),
    ((1, 1), (0, 1)), ((1, 0), (1, 1)), ((2, 0), (0, 1)), ((1, 0), (0, 2)),
    ((1, 0), (0, 1)), ((2, 0), (0, 2)), ((0, 1), (1, 0)), ((-1, 0), (0, -1)),
]


def bulk_lessons(rng, family):
    """Yield lesson tuples (prompt, narration, visual, checks, template) at scale."""
    if family == "comparison-search":
        return [binary(*_bulk_search(rng)) for _ in range(400)]
    if family == "vector-addition":
        return [vector((rng.randint(-4, 4), rng.randint(-4, 4)),
                        (rng.randint(-4, 4), rng.randint(-4, 4))) for _ in range(400)]
    if family == "stack-lifo":
        return [stack_or_queue(_bulk_ops(rng), False) for _ in range(400)]
    if family == "queue-fifo":
        return [stack_or_queue(_bulk_ops(rng), True) for _ in range(400)]
    if family == "empirical-probability":
        return [frequency("".join(rng.choice("HT") for _ in range(rng.randint(6, 8)))) for _ in range(400)]
    if family == "insertion-sort":
        return [insertion(sorted(rng.randint(-9, 9) for _ in range(rng.randint(3, 5)))
                           + [rng.randint(-9, 9)]) for _ in range(400)]
    if family == "matrix-transform":
        return [vector((rng.randint(-3, 3), rng.randint(-3, 3)), None,
                        rng.choice(_SIMPLE_MATRICES)) for _ in range(400)]
    if family == "arithmetic-mean":
        return [mean([rng.randint(-9, 9) for _ in range(rng.randint(2, 4))]) for _ in range(400)]
    if family == "bfs-traversal":
        return [traversal(*_bulk_graph(rng), True) for _ in range(400)]
    if family == "dfs-traversal":
        return [traversal(*_bulk_graph(rng), False) for _ in range(400)]
    if family == "selection-sort":
        return [selection_sort([rng.randint(-9, 9) for _ in range(5)]) for _ in range(400)]
    if family == "dot-product":
        return [dot_product(tuple(rng.randint(-5, 5) for _ in range(3)),
                             tuple(rng.randint(-5, 5) for _ in range(3))) for _ in range(400)]
    if family == "gradient-descent":
        out = []
        for _ in range(400):
            target = rng.randint(-5, 6)
            start = rng.randint(-8, 10)
            out.append(gradient_descent(target, start if start != target else start + 1))
        return out
    if family == "function-composition":
        return [composition(rng.randint(-4, 4), rng.choice([-3, -2, -1, 1, 2, 3]),
                             [rng.randint(-3, 5) for _ in range(3)]) for _ in range(400)]
    return []


def extend_lessons(lessons, extra, target):
    seen = {lesson[0] for lesson in lessons}
    out = list(lessons)
    for lesson in extra:
        if lesson[0] in seen:
            continue
        seen.add(lesson[0])
        out.append(lesson)
        if len(out) >= target:
            break
    return out


def build(output):
    root = Path(__file__).resolve().parent
    output.mkdir(parents=True, exist_ok=False)
    rows = read_jsonl(root / "candidates.jsonl")
    recipes = [
        ("comparison-search", [binary(*case) for case in SEARCH]),
        ("vector-addition", [vector(*case) for case in VECTORS]),
        ("stack-lifo", [stack_or_queue(case[0], False) for case in OPERATIONS]),
        ("empirical-probability", [frequency(case) for case in FREQUENCIES]),
        ("insertion-sort", [insertion(case) for case in INSERTIONS]),
        ("queue-fifo", [stack_or_queue(case[1], True) for case in OPERATIONS]),
        ("matrix-transform", [vector(case[0], None, case[1]) for case in TRANSFORMS]),
        ("arithmetic-mean", [mean(case) for case in MEANS]),
        ("bfs-traversal", [traversal(case[0], case[1], True) for case in BFS_CASES]),
        ("dfs-traversal", [traversal(case[0], case[1], False) for case in DFS_CASES]),
        ("selection-sort", [selection_sort(case) for case in SELECTION_CASES]),
        ("dot-product", [dot_product(*case) for case in DOT_CASES]),
        ("gradient-descent", [gradient_descent(*case) for case in GRADIENT_CASES]),
        ("function-composition", [composition(*case) for case in COMPOSITION_CASES]),
    ]
    rng = random.Random(1234)
    seen_prompts = {}
    recipes = [(family, extend_lessons(lessons, bulk_lessons(rng, family), 100))
               for family, lessons in recipes]
    for family, lessons in recipes:
        seen_prompts[family] = {lesson[0] for lesson in lessons}
        for index, (prompt, narration, visual, checks, template) in enumerate(lessons, 1):
            row = {
                "id": f"{family}-{index:02}",
                "family": family,
                "source_id": "original-curriculum",
                "prompt": prompt,
                "narration": narration,
                "target_seconds": 15,
                "scene": "Lesson",
                "code": template.replace("LESSON", repr(visual)),
                "checks": checks,
            }
            rows.append(row)
    alt_recipes = [
        ("dot-product", [dot_product(*case) for case in DOT_ALT]),
        ("gradient-descent", [gradient_descent(*case) for case in GRADIENT_ALT]),
        ("function-composition", [composition(*case) for case in COMPOSITION_ALT]),
        ("bfs-traversal", [traversal(case[0], case[1], True) for case in BFS_ALT]),
        ("dfs-traversal", [traversal(case[0], case[1], False) for case in DFS_ALT]),
        ("selection-sort", [selection_sort(case) for case in SELECTION_ALT]),
        ("comparison-search", [binary(*case) for case in SEARCH_ALT]),
        ("stack-lifo", [stack_or_queue(case[0], False) for case in OPERATIONS_ALT]),
        ("queue-fifo", [stack_or_queue(case[1], True) for case in OPERATIONS_ALT]),
        ("insertion-sort", [insertion(case) for case in INSERTIONS_ALT]),
    ]
    alt_recipes = [(family, extend_lessons(lessons, bulk_lessons(rng, family), 24))
                   for family, lessons in alt_recipes]
    for family, lessons in alt_recipes:
        lessons = [lesson for lesson in lessons if lesson[0] not in seen_prompts.get(family, set())]
        seen_prompts.setdefault(family, set()).update(lesson[0] for lesson in lessons)
        for index, (prompt, narration, visual, checks, _template) in enumerate(lessons, 1):
            rows.append({
                "id": f"{family}-alt-{index:02}",
                "family": family,
                "source_id": "original-curriculum",
                "prompt": prompt,
                "narration": narration,
                "target_seconds": 15,
                "scene": "Lesson",
                "code": CIRCLE_CODE.replace("LESSON", repr(visual)),
                "checks": checks,
            })
    write_jsonl(output / "candidates.jsonl", rows)
    print(f"Prepared {len(rows)} candidates across {len(recipes)} training families")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    build(parser.parse_args().out)
