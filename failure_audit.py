# V5 audit CLI
"""Summarize first failures and independent judge flags from grounded outcomes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path


ARMS = ('base', 'sft', 'dpo')
SECTIONS = ('seen_skills', 'transfer', 'legacy')
STAGES = ('invalid', 'wrong_operands', 'bad_trace', 'render', 'review', 'pass')


def stage(row):
    if not row['valid']:
        return 'invalid'
    if row['section'] != 'legacy' and not row['exact_inputs']:
        return 'wrong_operands'
    if not row['consistent']:
        return 'bad_trace'
    if not row['rendered'] or row['status'] in ('render_failed', 'render_pending', 'duration_out_of_range'):
        return 'render'
    return 'pass' if row['status'] == 'accepted' else 'review'


def audit(lines):
    report = {arm: {section: dict(n=0, stages=dict.fromkeys(STAGES, 0),
                                 failing_fields=defaultdict(Counter))
                    for section in SECTIONS} for arm in ARMS}
    seen = defaultdict(set)
    sections = {}
    duplicates = Counter()
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            key, arm, section = row['id'], row['arm'], row['section']
            group = report[arm][section]
            if sections.setdefault(key, section) != section:
                raise ValueError('inconsistent section for id')
            if arm in seen[key]:
                duplicates[arm] += 1
                continue
            seen[key].add(arm)
            group['n'] += 1
            group['stages'][stage(row)] += 1
            # Votes may exist even when an earlier stage failed.
            for judge, fields in row['votes'].items():
                group['failing_fields'][judge].update(
                    name for name, passed in fields.items() if passed is False)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f'line {number}: invalid outcome ({exc})') from exc

    if not seen:
        raise ValueError('empty outcomes')
    missing = Counter(arm for arms in seen.values() for arm in ARMS if arm not in arms)
    if duplicates or missing:
        return dict(error='unpaired outcomes', duplicate_arms=duplicates, missing_arms=missing)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outcomes', type=Path, metavar='outcomes.jsonl')
    args = parser.parse_args()
    try:
        with args.outcomes.open(encoding='utf-8') as lines:
            result = audit(lines)
    except (OSError, ValueError) as exc:
        result = {'error': str(exc)}
    print(json.dumps(result, indent=2))
    return int('error' in result)


if __name__ == '__main__':
    raise SystemExit(main())
