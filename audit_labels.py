"""Read-only local audit of dataset-v1. Never execute scene code."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import build_curriculum
from pipeline import (digest, index, normalized_prompt_tokens, quality_status, read_jsonl,
                      template_hash, token_jaccard, write_jsonl)
from verify_curriculum import _lesson_literal, verify_row


def reconstruct(audit, candidates):
    by_id = index(candidates, 'id')
    accepted = []
    for key, entry in index(audit, 'id').items():
        if entry['status'] != 'accepted':
            continue
        if key not in by_id or digest(by_id[key]) != entry['fingerprint']:
            raise ValueError(f'Cannot reproduce accepted candidate: {key}')
        accepted.append(by_id[key])
    return accepted


def training_record(row):
    completion = {k: row[k] for k in ('scene', 'target_seconds', 'narration', 'code')}
    return {'messages': [
        {'role': 'user', 'content': row['prompt']},
        {'role': 'assistant', 'content': json.dumps(completion, ensure_ascii=False)},
    ]}


def risks(row):
    if row.get('source_id') != 'original-curriculum':
        return
    family = row['family']
    if family in ('stack-lifo', 'queue-fifo'):
        if any(c.strip() == 'Removal order:' for c in row['checks']):
            yield 'empty_removals'
    if family not in ('vector-addition', 'matrix-transform'):
        return
    _, first, second, end, _ = _lesson_literal(row['code'])
    points = [first, end] if second is None else [first, second, end]
    # VECTOR_CODE uses [-5, 5] on both axes, including the translated tip.
    if any(abs(x) > 5 for point in points for x in point):
        yield 'off_grid'
    if any(not any(point) for point in points):
        yield 'zero_arrow'
    if len(set(points)) < len(points):
        yield 'coincident_arrows'
    a, b = points[:2]
    if a[0] * b[1] == a[1] * b[0]:
        yield 'degenerate_geometry'


def normalize(prompt):
    return ' '.join(prompt.casefold().split())


def audit_rows(rows, train, benchmark):
    expected = Counter(digest(training_record(r)) for r in rows)
    actual = Counter(map(digest, train))
    held_out = index(benchmark, 'id')
    prompts = {normalize(b['prompt']) for b in benchmark}
    tokens = [normalized_prompt_tokens(p) for p in prompts]
    families = Counter(r['family'] for r in rows)
    flags = defaultdict(list, {name: [] for name in (
        'off_grid', 'zero_arrow', 'coincident_arrows', 'degenerate_geometry', 'empty_removals')})
    verification = Counter()
    overlaps = []
    for row in rows:
        status, detail = verify_row(row)
        verification[detail] += 1
        if status is False:
            flags['verification_failed'].append(row['id'])
        for flag in risks(row):
            flags[flag].append(row['id'])
    for line, record in enumerate(train, 1):
        prompt = record['messages'][0]['content']
        words = normalized_prompt_tokens(prompt)
        if normalize(prompt) in prompts or any(token_jaccard(words, t) >= .85 for t in tokens):
            overlaps.append(line)
    return {
        'accepted': len(rows), 'train': len(train),
        'missing_messages': sum((expected - actual).values()),
        'unexpected_messages': sum((actual - expected).values()),
        'benchmark': len(benchmark), 'prompt_overlap_lines': overlaps,
        'id_overlap': sorted(r['id'] for r in rows if r['id'] in held_out),
        'family_overlap': sorted(families.keys() & {b['family'] for b in benchmark}),
        'verification': verification, 'families': families,
        'unique_prompts': len({normalize(r['prompt']) for r in rows}),
        'unique_code': len({r['code'] for r in rows}),
        'unique_narrations': len({r['narration'] for r in rows}),
        'templates': Counter(template_hash(r['code']) for r in rows),
        'flagged_rows': len({key for ids in flags.values() for key in ids}),
        'risks': {k: {'count': len(ids), 'examples': ids[:10]} for k, ids in flags.items()},
    }


def evidence_audit(rows, source, adjudication, output):
    renders = index(read_jsonl(source / 'evidence/render/renders.jsonl'), 'id')
    first = index(read_jsonl(source / 'evidence/judge/reviews.jsonl'), 'id')
    final = index(read_jsonl(adjudication / 'reviews-merged.jsonl'), 'id')
    ledger, eligible = [], []
    for row in rows:
        key = row['id']
        receipt, initial, last = renders[key], first[key], final[key]
        fp = digest(row)
        original = quality_status(row, fp, receipt, initial)
        if quality_status(row, fp, receipt, last) != 'accepted':
            raise ValueError(f'{key}: invalid final evidence')
        reasons = list(risks(row))
        if original != 'accepted':
            if (original != 'review_failed' or last.get('adjudicated_by') != last.get('judge_model')
                    or not last.get('judge_model') or initial['judge_model'] == last['judge_model']):
                raise ValueError(f'{key}: unverified override')
            reasons.append('judge_conflict')
        if verify_row(row)[0] is not True:
            reasons.append('needs_manual_verification')
        ledger.append(dict(id=key, fingerprint=fp, video_sha256=receipt['video_sha256'],
                           first=initial, final=last, hold_reasons=reasons))
        if not reasons:
            eligible.append(training_record(row))
    output.mkdir(parents=True, exist_ok=False)
    write_jsonl(output / 'review-ledger.jsonl', ledger)
    write_jsonl(output / 'screened-candidates.jsonl', eligible)
    return {'screened_candidates': len(eligible), 'held': len(rows)-len(eligible),
            'hold_reasons': Counter(r for entry in ledger for r in entry['hold_reasons'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, nargs=3, metavar=('SOURCE', 'ADJUDICATION', 'OUTPUT'))
    args = parser.parse_args()
    dataset = Path(__file__).resolve().parent / 'dataset-v1'
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        output = Path(tmp) / 'rebuild'
        build_curriculum.build(output)
        rows = reconstruct(read_jsonl(dataset / 'audit.jsonl'), read_jsonl(output / 'candidates.jsonl'))
    report = audit_rows(rows, read_jsonl(dataset / 'train.jsonl'), read_jsonl(dataset / 'benchmark.jsonl'))
    if args.evidence:
        report.update(evidence_audit(rows, *args.evidence))
    print(json.dumps(report, indent=2))
    return int(any(report[k] for k in ('missing_messages', 'unexpected_messages',
                                       'prompt_overlap_lines', 'id_overlap', 'family_overlap'))
               or 'verification_failed' in report['risks'])


if __name__ == '__main__':
    sys.exit(main())
