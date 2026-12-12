import unittest

import audit_labels as audit
from build_curriculum import stack_or_queue, vector
from pipeline import digest


def candidate(family, lesson):
    prompt, narration, visual, checks, template = lesson
    return dict(id='sample', family=family, source_id='original-curriculum',
                prompt=prompt, narration=narration, checks=checks, scene='Lesson',
                target_seconds=15, code=template.replace('LESSON', repr(visual)))


class LabelTests(unittest.TestCase):
    def test_overturned_review_cannot_automatically_enter_next_export(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from pipeline import build, read_jsonl, write_jsonl
        row = candidate('stack-lifo', stack_or_queue('+A +B -', False))
        receipt = dict(id='sample', fingerprint=digest(row), video_sha256='a'*64,
                       success=True, duration_seconds=15)
        review = dict(receipt, correctness=True, layout=True, pedagogy=True,
                      narration_alignment=True, adjudicated_by='second')
        root = Path(__file__).resolve().parent.parent
        with TemporaryDirectory() as tmp:
            paths = {name: Path(tmp) / name for name in ('candidates', 'renders', 'reviews')}
            for path, record in zip(paths.values(), (row, receipt, review), strict=True):
                write_jsonl(path, [record])
            out = Path(tmp) / 'export'
            build(SimpleNamespace(**paths, out=out, sources=root / 'sources.jsonl',
                                  splits=root / 'splits.jsonl', benchmark=root / 'benchmark.jsonl'))
            self.assertEqual(read_jsonl(out / 'audit.jsonl')[0]['status'], 'judge_disagreement')
            self.assertEqual(read_jsonl(out / 'sft.jsonl'), [])

    def test_reconstruction_requires_identity_and_content(self):
        row = {'id': 'a', 'prompt': 'original'}
        entries = [dict(id='a', status='accepted', fingerprint=digest(row)),
                   dict(id='b', status='rejected')]
        self.assertEqual(audit.reconstruct(entries, [row]), [row])
        for candidates in ([], [dict(row, prompt='changed')], [row, row]):
            with self.assertRaises(ValueError):
                audit.reconstruct(entries, candidates)

    def test_grid_and_geometry(self):
        def flags(a, b):
            return set(audit.risks(candidate('vector-addition', vector(a, b))))

        self.assertFalse(flags((5, 0), (0, -5)))
        self.assertIn('off_grid', flags((4, 1), (2, -1)))
        self.assertIn('off_grid', flags((1, 2), (-6, 0)))
        self.assertIn('zero_arrow', flags((1, 2), (-1, -2)))
        matrix = candidate('matrix-transform', vector((1, 2), None, ((1, 0), (0, 1))))
        self.assertEqual(set(audit.risks(matrix)), {'coincident_arrows', 'degenerate_geometry'})

    def test_no_removal_vs_empty_final_state(self):
        for queue, family in enumerate(('stack-lifo', 'queue-fifo')):
            for ops, expected in [('+A', True), ('+A -', False)]:
                row = candidate(family, stack_or_queue(ops, queue))
                self.assertEqual('empty_removals' in audit.risks(row), expected)

    def test_message_corruption_and_benchmark_leak(self):
        row = candidate('vector-addition', vector((1, 0), (0, 1)))
        message = audit.training_record(row)
        message['messages'][1]['content'] = '{}'
        benchmark = [dict(row, prompt=row['prompt'].upper())]
        report = audit.audit_rows([row], [message], benchmark)
        self.assertEqual(report['missing_messages'], 1)
        self.assertEqual(report['unexpected_messages'], 1)
        self.assertEqual(report['prompt_overlap_lines'], [1])
        self.assertEqual(report['family_overlap'], ['vector-addition'])
        self.assertEqual(report['id_overlap'], ['sample'])
