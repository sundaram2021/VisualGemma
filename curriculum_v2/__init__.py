"""Original short lessons. No teacher-written code or downloaded prose."""
import ast
import hashlib
import json
from textwrap import indent

from . import algebra, calculus, cs, geometry, number, stats

MODULES = (algebra, calculus, cs, geometry, number, stats)


def fingerprint(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def compose(row):
    lines = [f'self.add(Text({row["title"]!r}, font_size=38).move_to(UP * 3.45))']
    for direction, speech, snippet in row['beats']:
        if not direction.strip() or not 5 <= len(speech.split()) <= 11:
            raise ValueError('missing instruction or unsuitable speech length')
        lines.extend([snippet, 'self.wait(4)'])
    code = 'from manim import *\n\n\nclass Lesson(Scene):\n    def construct(self):\n'
    code += indent('\n'.join(lines), '        ') + '\n'
    compile(code, '<lesson>', 'exec')
    return code


def lessons():
    seen = set()
    for module in MODULES:
        for row in module.lessons():
            if len(row['beats']) != 3 or not module.verify(row) or module.verify(dict(row, answer='999999')):
                raise ValueError(row['prompt'])
            code = compose(row)
            signature = ast.dump(ast.parse(code))
            prompt = ' '.join(row['prompt'].casefold().split())
            if prompt in seen or signature in seen:
                raise ValueError('duplicate lesson: ' + prompt)
            seen.update((prompt, signature))
            yield dict(row, id=row['family'] + '-' + fingerprint(prompt)[:12], code=code,
                       domain=module.__name__.split('.')[-1])
