"""Package original, render-screened lessons. Run after render_v2.py."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import re
import shutil

from curriculum_v2 import lessons, fingerprint
from pipeline import read_jsonl, normalized_prompt_tokens, token_jaccard

REVISION = '4ecc2ba63bcac23ba4a767fc87025b1450f84c9c'
# One unseen concept family per domain; all views of each lesson stay together.
VALIDATION = {'quadratic-minimum', 'related-rates', 'row-major-address',
              'circle-chord', 'divisor-count', 'missing-category'}


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_receipt(row, folder):
    path = folder / row['id']
    data = json.loads(path.with_suffix('.json').read_bytes())
    if (data['id'] != row['id'] or data['fingerprint'] != fingerprint(row)
            or data.get('error') or data['renderer'] != '0.19.0'
            or not re.fullmatch('[0-9a-f]{64}', data['video_sha256'])
            or data['sheet_sha256'] != sha(path.with_suffix('.jpg'))
            or not 14.9 <= data['duration'] <= 15.1 or data['holds'] != [1,6,11]):
        raise ValueError('unverified evidence: ' + row['id'])
    return data


def tasks(row, i):
    question, code = row['prompt'], row['code']
    beats = [{'start': j*5, 'end': j*5+5, 'visual': visual, 'speech': speech}
             for j, (visual, speech, _) in enumerate(row['beats'])]
    narration = ' '.join(b['speech'] for b in beats)
    solution = dict(scene='Lesson', target_seconds=15, narration=narration, code=code)
    yield 'animation', ('Create a 15-second Manim CE scene with a written voiceover. Return JSON with '
                        'scene, target_seconds, narration and code. ' + question), solution
    if i < 12:
        yield 'storyboard', ('Plan a three-beat visual explanation in 15 seconds. Return the title, '
                             'timed beats with visuals and speech, and final answer as JSON. ' + question), {
                                 'title': row['title'], 'beats': beats, 'answer': row['answer']}
    if i % 2:
        yield 'timing', ('Write one voiceover cue per shot, each five seconds. Return JSON with '
                         'start, end and speech for each. ' + question + '\nShots: ' +
                         encode([b['visual'] for b in beats])), [
                             {k:b[k] for k in ('start','end','speech')} for b in beats]
    if i in (0, 2, 4, 6, 8, 10):
        # Corrupt a real play statement. The target is a minimal patch, not another copy of the scene.
        lines = code.splitlines()
        plays = [j for j, line in enumerate(lines) if 'self.play(' in line]
        j = plays[(i//2) % len(plays)]
        original = lines[j]
        lines[j] = (original[:-1] if i < 6 else original.replace('run_time=1', 'run_time='))
        broken = '\n'.join(lines)+'\n'
        try:
            compile(broken, '<broken>', 'exec')
        except SyntaxError as error:
            failure = error.msg
        else:
            raise ValueError('invalid repair pair')
        lines[j] = original
        if '\n'.join(lines)+'\n' != code:
            raise ValueError('patch does not reproduce verified clip')
        if len(original) > 950:
            yield 'repair', ('Fix this single animation statement inside construct. Use a one-second transition. '
                             'Return JSON with replacement. '+failure+'\n'+broken.splitlines()[j]), {'replacement':original}
        else:
            yield 'repair', ('Restore the one broken animation call. Each transition takes one second. '
                         'Return a JSON patch with a one-based line number and replacement. '
                         f'Python reports: {failure}\n{broken}'), dict(line=j+1, replacement=original)
    if i >= 12:
        marker = '        self.wait(4)\n'
        parts = code.split(marker)
        if len(parts) != 4:
            raise ValueError('bad continuation boundary')
        prefix = marker.join(parts[:2])+marker
        yield 'continuation', ('Complete the last five seconds of this Manim scene. Keep the current '
                              'diagram, add the conclusion and give its voiceover. Return JSON with '
                              'append_code and speech. '+question+'\n'+prefix), {
                                  'append_code': code[len(prefix):], 'speech': beats[-1]['speech']}
    if i in (1, 5, 9, 13):
        # Analytic frame constraint, not a claim that the bad variant was rendered.
        line = code.splitlines()[5]
        if 'UP * 3.45' not in line:
            raise ValueError('unexpected title')
        axis,offset,limit = [('UP',5,4),('DOWN',6,4),('LEFT',8,7.11),('RIGHT',9,7.11)][i//4]
        bad = line.replace('UP * 3.45', f'{axis} * {offset}')
        yield 'layout', ('The title center is outside the frame (x: ±7.11, y: ±4). '
                        'Center it 0.55 units below the top edge. Return JSON with reason and '
                        'replacement for this line:\n'+bad), {
                            'reason': f'{offset} units {axis.lower()} exceeds the {limit} unit boundary. Use y=4-0.55=3.45.',
                            'replacement': line}


def build(out, evidence):
    from huggingface_hub import hf_hub_download
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file(hf_hub_download('google/gemma-4-E4B-it', 'tokenizer.json',
                                                    revision=REVISION, token=False))
    root = Path(__file__).resolve().parent
    benchmark = read_jsonl(root/'benchmark.jsonl')
    held = [normalized_prompt_tokens(b['prompt']) for b in benchmark]
    old = {r['messages'][0]['content'].casefold() for r in read_jsonl(root/'dataset-v1/train.jsonl')}
    groups = defaultdict(list)
    for row in lessons():
        if row['prompt'].casefold() in old or any(token_jaccard(normalized_prompt_tokens(row['prompt']),
                                                              ref) >= .85 for ref in held):
            raise ValueError('prompt overlap: '+row['id'])
        groups[row['family']].append(row)
    if not VALIDATION <= groups.keys() or len(groups) != 36:
        raise ValueError('unexpected split')
    outputs, ledger, seen = defaultdict(list), [], set()
    for family, members in sorted(groups.items()):
        split = 'validation' if family in VALIDATION else 'train'
        for i,row in enumerate(sorted(members, key=lambda r:r['id'])):
            receipt = check_receipt(row, evidence)
            ledger.append({**receipt, 'family':family, 'domain':row['domain'], 'split':split,
                           'question':row['prompt'], 'reference_answer':row['answer'],
                           'source':'original_programmatic_v2', 'review':'automatic_only'})
            for kind, prompt, response in tasks(row, i):
                if prompt in seen:
                    raise ValueError('duplicate task prompt: '+prompt[:120])
                seen.add(prompt)
                assistant = encode(response)
                length = len(tokenizer.encode(prompt+'\n'+assistant).ids)
                if length > 1984:
                    raise ValueError(f'{row["id"]} {kind} too long: {length}')
                messages = [dict(role='user',content=prompt), dict(role='assistant',content=assistant)]
                outputs[split].append(dict(messages=messages, lesson_id=row['id'], task=kind,
                                           family=family, content_tokens=length))
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(root/'curriculum_v2/DATASET_CARD.md',out/'README.md')
    def save(name, rows):
        (out/name).write_bytes(''.join(encode(r)+'\n' for r in rows).encode())
    report = {'version':'v2-screened','tokenizer_revision':REVISION, 'lessons':len(ledger),
              'validation_families':sorted(VALIDATION),'review':'automatic_only'}
    for split, rows in outputs.items():
        random.Random(42).shuffle(rows)
        save(split+'.jsonl',rows)
        report[split] = {'tasks':Counter(r['task'] for r in rows), 'records':len(rows),
                         'lessons':len({r['lesson_id'] for r in rows}),
                         'max_content_tokens':max(r['content_tokens'] for r in rows)}
    save('labels.jsonl',ledger)
    save('benchmark.jsonl',benchmark)
    report['sha256'] = {p.name:sha(p) for p in sorted(out.glob('*.jsonl'))}
    (out/'manifest.json').write_bytes(json.dumps(report,indent=2).encode())
    sheets = out/'sheets'
    sheets.mkdir()
    for item in ledger:
        shutil.copyfile(evidence/(item['id']+'.jpg'), sheets/(item['id']+'.jpg'))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('build/dataset-v2'))
    parser.add_argument('--evidence', type=Path, default=Path('build/v2-evidence'))
    opts = parser.parse_args()
    build(opts.out, opts.evidence)
