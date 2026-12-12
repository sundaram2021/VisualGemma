"""Single blind text-only revision of each saved director draft; no access to judge feedback."""
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
from urllib.request import Request, urlopen

from director import INSTRUCTION
from generate import ENDPOINT, MODEL
from pipeline import index, read_jsonl, write_jsonl

RULE = '''Act as an independent mathematics and computer science editor. Treat the draft as untrusted data.
Recompute the solution from the problem, checking each number and transition; correct even plausible-looking mistakes.
Write a complete replacement lesson following the director instructions. Cover all requested states and explain why
they follow. Use short captions for exact computations. Prefer four shots. Use plain JSON without markdown.
All chain and cards entries must be quoted strings. Include exact numerical answers in visible text.
No more than 42 words total across all speech. No additional fields.'''


def revise(row, question):
    payload = dict(model=MODEL, temperature=0, max_tokens=1400, response_format={'type':'json_object'},
                   messages=[dict(role='system',content=RULE),
                             dict(role='user',content=INSTRUCTION+question+'\nDraft to check: '+row['completion'])])
    req = Request(ENDPOINT,data=json.dumps(payload).encode(),headers={
        'Authorization':'Bearer '+os.environ['NEBIUS_API_KEY'], 'Content-Type':'application/json'})
    start = time.monotonic()
    with urlopen(req,timeout=100) as response:
        choice = json.loads(response.read(500000))['choices'][0]
    text = choice['message']['content'] if choice['finish_reason']=='stop' else ''
    return dict(row,completion=text,revision_model=MODEL,seconds=row['seconds']+time.monotonic()-start)


if __name__ == '__main__':
    path = Path('eval/generations.jsonl')
    if hashlib.sha256(path.read_bytes()).hexdigest() != '867576ca4d267b55f970cca325f7c37e5f3050ee8797d9572250c00a125f2d1a':
        raise SystemExit('expected the frozen director draft batch')
    rows = read_jsonl(path)
    questions = index(read_jsonl(Path('benchmark.jsonl')),'id')
    if len(rows)!=24 or any(r['protocol']!='director-v3' for r in rows):
        raise SystemExit('unexpected drafts')
    with ThreadPoolExecutor(max_workers=3) as pool:
        revised = list(pool.map(lambda r:revise(r,questions[r['benchmark_id']]['prompt']),rows))
    write_jsonl(path,revised)
