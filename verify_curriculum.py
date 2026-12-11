"""Deterministic, independent recomputation of curriculum answer traces.

Parses the inputs back out of each prompt, re-simulates the lesson with
fresh logic (not build_curriculum's functions), and compares the expected
steps / captions / answers against the literal lesson data embedded in the
candidate code and against the row's reference checks.

Returns (True, "pass"), (False, reason) on mismatch, or (None, reason)
when the row is not a deterministic curriculum row (e.g. hand-written
pilot rows), in which case the gate does not apply.
"""
import ast
import re
from fractions import Fraction

TRANSFER_FAMILIES = {
    "comparison-search", "vector-addition", "stack-lifo", "empirical-probability",
    "insertion-sort", "queue-fifo", "matrix-transform", "arithmetic-mean",
    "bfs-traversal", "dfs-traversal", "selection-sort", "dot-product",
    "gradient-descent", "function-composition",
}


def _lesson_literal(code):
    """Extract the literal lesson tuple embedded in generated scene code."""
    tree = ast.parse(code)
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.Assign) and isinstance(sub.value, ast.Tuple):
                try:
                    value = ast.literal_eval(sub.value)
                except (ValueError, SyntaxError):
                    continue
                if isinstance(value, tuple) and value and isinstance(value[0], str):
                    return value
    return None


def _ints(text):
    return [int(x) for x in re.findall(r"-?\d+", text)]


def _expected(family, prompt):
    """Independently simulate from prompt-parsed inputs. Returns dict or None."""
    if family == "comparison-search":
        m = re.search(r"for (-?\d+) in \[([^\]]+)\]", prompt)
        if not m:
            return None
        target = int(m.group(1))
        values = [int(x) for x in m.group(2).split(",")]
        low, high, steps = 0, len(values) - 1, []
        while low <= high:
            mid = (low + high) // 2
            value = values[mid]
            decision = "found" if value == target else ("keep right" if target > value else "keep left")
            steps.append(f"Active {low} to {high} | index {mid}: {value} | {decision}")
            if value == target:
                break
            if target > value:
                low = mid + 1
            else:
                high = mid - 1
        if low > high:
            steps.append(f"Interval empty | {target} is absent")
        sentences = []
        low, high = 0, len(values) - 1
        while low <= high:
            mid = (low + high) // 2
            sentences.append(f"Index {mid} holds {values[mid]}.")
            if values[mid] == target:
                break
            if target > values[mid]:
                low = mid + 1
            else:
                high = mid - 1
        return {"captions": steps, "narration_fragments": sentences}
    if family in ("stack-lifo", "queue-fifo"):
        m = re.search(r"for ((?:[+-][A-Z]? ?)+)\. A plus", prompt)
        if not m:
            return None
        queue = family == "queue-fifo"
        state, steps = [], []
        for op in m.group(1).split():
            if op[0] == "+":
                state.append(op[1])
                steps.append(f"{'Enqueue' if queue else 'Push'} {op[1]}")
            else:
                value = state.pop(0 if queue else -1)
                steps.append(f"{'Dequeue' if queue else 'Pop'} returns {value}")
        removed = [s.split()[-1] for s in steps if "returns" in s]
        return {"captions": steps, "final": ", ".join(state) or "empty",
                "narration_fragments": [f"Removals return {', then '.join(removed)}",
                                        f"Final state: {', '.join(state) or 'empty'}"]}
    if family == "empirical-probability":
        m = re.search(r"heads in ([HT ]+) after", prompt)
        if not m:
            return None
        seq = m.group(1).split()
        half = len(seq) // 2
        return {"captions": [f"{seq[:half].count('H')} / {half} heads",
                              f"{seq.count('H')} / {len(seq)} heads"],
                "narration_fragments": [f"After {half} flips, {seq[:half].count('H')} are heads",
                                        f"After {len(seq)} flips, {seq.count('H')} are heads"]}
    if family == "insertion-sort":
        m = re.search(r"element in \[([^\]]+)\]", prompt)
        if not m:
            return None
        values = [int(x) for x in m.group(1).split(",")]
        prefix, key = values[:-1], values[-1]
        index = sum(v <= key for v in prefix)
        result = prefix[:index] + [key] + prefix[index:]
        return {"result": result, "shifts": len(prefix) - index, "index": index,
                "narration_fragments": [f"Insert at zero-based index {index}"]}
    if family == "arithmetic-mean":
        m = re.search(r"mean of \[([^\]]+)\]", prompt)
        if not m:
            return None
        values = [int(x) for x in m.group(1).split(",")]
        total = sum(values)
        return {"total": total, "count": len(values), "mean": str(Fraction(total, len(values))),
                "narration_fragments": [f"The exact mean is {Fraction(total, len(values))}"]}
    if family == "vector-addition":
        m = re.search(r"vectors \((-?\d+, -?\d+)\) and \((-?\d+, -?\d+)\)", prompt)
        if not m:
            return None
        a = tuple(int(x) for x in m.group(1).split(", "))
        b = tuple(int(x) for x in m.group(2).split(", "))
        end = (a[0] + b[0], a[1] + b[1])
        return {"caption": f"{a} + {b} = {end}", "narration_fragments": [str(end)]}
    if family == "matrix-transform":
        m = re.search(r"matrix (\(.*?\)) on vector \((-?\d+, -?\d+)\)", prompt)
        if not m:
            return None
        matrix = ast.literal_eval(m.group(1))
        first = tuple(int(x) for x in m.group(2).split(", "))
        end = tuple(sum(a * b for a, b in zip(first, row)) for row in matrix)
        return {"caption": f"{first} maps to {end}", "narration_fragments": [str(end)]}
    if family in ("bfs-traversal", "dfs-traversal"):
        m = re.search(r"starting at (\S+) on the undirected graph with edges ([^.]+)\.", prompt)
        if not m:
            return None
        start = m.group(1)
        graph = {}
        for pair in m.group(2).split(", "):
            a, b = pair.split("-")
            graph.setdefault(a, []).append(b)
            graph.setdefault(b, []).append(a)
        order, distance = [start], {start: 0}
        captions = [f"Start at {start} (distance 0)"]
        if family == "bfs-traversal":
            queue = [start]
            while queue:
                node = queue.pop(0)
                for nxt in graph.get(node, []):
                    if nxt not in distance:
                        distance[nxt] = distance[node] + 1
                        order.append(nxt)
                        captions.append(f"Discover {nxt} (distance {distance[nxt]})")
                        queue.append(nxt)
        else:
            def visit(node):
                for nxt in graph.get(node, []):
                    if nxt not in distance:
                        distance[nxt] = distance[node] + 1
                        order.append(nxt)
                        captions.append(f"Visit {nxt}")
                        visit(nxt)
            visit(start)
        return {"captions": captions,
                "narration_fragments": [f"Discovery order: {', '.join(order)}"]}
    if family == "selection-sort":
        m = re.search(r"selection sort on \[([^\]]+)\]", prompt)
        if not m:
            return None
        state = [int(x) for x in m.group(1).split(", ")]
        captions = []
        for i in range(3):
            j = min(range(i, len(state)), key=lambda t: state[t])
            state[i], state[j] = state[j], state[i]
            captions.append(f"Pass {i + 1}: minimum {state[i]} fixed at index {i}")
        return {"captions": captions,
                "narration_fragments": [f"fixed prefix is {state[:3]}"]}
    if family == "dot-product":
        m = re.search(r"vectors \((-?\d+(?:, -?\d+)+)\) and \((-?\d+(?:, -?\d+)+)\)", prompt)
        if not m:
            return None
        a = [int(x) for x in m.group(1).split(", ")]
        b = [int(x) for x in m.group(2).split(", ")]
        products = [x * y for x, y in zip(a, b, strict=True)]
        return {"captions": ["Component products", f"Sum = {sum(products)}"],
                "narration_fragments": [f"The dot product is {sum(products)}"]}
    if family == "gradient-descent":
        m = re.search(r"loss \(w - (-?\d+)\)\^2 starting at w = (-?\d+)", prompt)
        if not m:
            return None
        target, w = int(m.group(1)), Fraction(int(m.group(2)))
        captions = [f"w0 = {w}"]
        for i in range(1, 4):
            w = w - Fraction(1, 4) * 2 * (w - target)
            captions.append(f"w{i} = {w}")
        return {"captions": captions,
                "narration_fragments": [f"After three steps w is {w}"]}
    if family == "function-composition":
        m = re.search(r"inputs \[([^\]]+)\], where f\(x\) = x \+ (-?\d+) and g\(x\) = (-?\d+)x", prompt)
        if not m:
            return None
        inputs = [int(x) for x in m.group(1).split(", ")]
        offset, multiplier = int(m.group(2)), int(m.group(3))
        after_f = [x + offset for x in inputs]
        after_g = [multiplier * x for x in after_f]
        return {"captions": ["Inputs", f"Apply inner f(x) = x + {offset}",
                              f"Apply outer g(x) = {multiplier}x"],
                "narration_fragments": [f"Final outputs: {after_g}"]}
    return None


def _embedded_captions(lesson, family):
    if lesson is None:
        return None
    if family in ("vector-addition", "matrix-transform"):
        return [lesson[-1]]  # caption is last element of the 5-tuple
    # TRACE shapes: (title, [(values, active, caption), ...])
    if len(lesson) == 2 and isinstance(lesson[1], list):
        return [step[2] for step in lesson[1]]
    return None


def verify_row(row):
    """Return (status, detail): status True=pass, False=fail, None=n/a."""
    if row.get("source_id") != "original-curriculum":
        return None, "not_original_curriculum"
    family = row.get("family")
    if family not in TRANSFER_FAMILIES or not row.get("checks"):
        return None, "no_deterministic_recipe"
    expected = _expected(family, row.get("prompt", ""))
    if expected is None:
        return False, "prompt_unparseable"
    try:
        lesson = _lesson_literal(row["code"])
    except (SyntaxError, ValueError):
        return False, "code_unparseable"
    captions = _embedded_captions(lesson, family)
    if captions is None:
        return False, "lesson_literal_not_found"
    narration = row.get("narration", "")
    checks_text = " ".join(row.get("checks", []))
    if family in ("comparison-search", "stack-lifo", "queue-fifo", "empirical-probability",
                  "bfs-traversal", "dfs-traversal", "selection-sort", "dot-product",
                  "gradient-descent", "function-composition"):
        if captions != expected["captions"]:
            return False, f"caption_mismatch embedded={captions} expected={expected['captions']}"
    elif family == "insertion-sort":
        want = [str(expected["result"]), f"Shift count {expected['shifts']}",
                f"New index {expected['index']}"]
        if not all(w in checks_text for w in want):
            return False, f"insertion_checks_mismatch expected={want}"
    elif family == "arithmetic-mean":
        want = f"Sum {expected['total']}, count {expected['count']}, exact mean {expected['mean']}"
        if want not in checks_text:
            return False, f"mean_checks_mismatch expected={want!r} got={checks_text!r}"
    elif family in ("vector-addition", "matrix-transform"):
        if captions != [expected["caption"]]:
            return False, f"vector_caption_mismatch embedded={captions} expected={expected['caption']}"
        if expected["caption"].split(" maps to ")[-1] not in checks_text and \
                expected["caption"].split(" = ")[-1] not in checks_text:
            return False, "vector_endpoint_missing_from_checks"
    for fragment in expected.get("narration_fragments", []):
        if fragment not in narration:
            return False, f"narration_fragment_missing={fragment!r}"
    # Narration/captions must carry the decisive numbers (guards narration
    # corruption a code-only check would miss). Restricted to families whose
    # narration spells the answer numerically; stack/binary/insertion are
    # already fully pinned by the caption/check comparisons above.
    if family in ("empirical-probability", "arithmetic-mean", "vector-addition", "matrix-transform"):
        haystack = re.sub(r"\s+", "", narration + " ".join(captions))
        for token in re.findall(r"-?\d+(?:/\d+)?", checks_text):
            if re.sub(r"\s+", "", token) not in haystack:
                return False, f"check_number_{token}_absent_from_narration_and_captions"
    return True, "pass"
