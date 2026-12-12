import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import evaluate as ev
from pipeline import digest, write_jsonl


class PairedTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.paths = [self.root / p for p in ('checked', 'reviews', 'renders')]
        benchmark = [{'id': 'test', 'prompt': 'Show one', 'checks': ['one']}]
        write_jsonl(self.root / 'benchmark.jsonl', benchmark)
        self.rows = [{'benchmark_id': 'test', 'arm': a, 'completion': 'not JSON'} for a in ev.ARMS]
        self.rows[1]['completion'] = json.dumps(dict(scene='Lesson', code='class Lesson: pass',
                                                     narration='One.', target_seconds=15))
        write_jsonl(self.paths[0], self.rows)
        scene = ev.probe(ev.load_generations(self.paths[0], benchmark)[1])
        self.render = dict(id=scene['id'], fingerprint=digest(scene), success=True,
                           video_sha256='a'*64, sheet_sha256='b'*64, duration_seconds=15)
        votes = {m:dict.fromkeys(ev.FIELDS, True) for m in ev.JUDGES}
        self.review = dict(self.render, votes=votes, **dict.fromkeys(ev.FIELDS, True))

    def test_single_veto_blocks_pass(self):
        self.review['votes'][ev.JUDGES[0]]['layout'] = False
        with self.assertRaisesRegex(ValueError, 'invalid review'):
            self.report()
        self.review['layout'] = False
        self.assertEqual(self.report()['adapter']['primary_endpoint'], 0)

    def report(self):
        write_jsonl(self.paths[1], [self.review])
        write_jsonl(self.paths[2], [self.render])
        with redirect_stdout(io.StringIO()) as output:
            ev.score(self.root, *self.paths)
        return json.loads(output.getvalue())

    def test_failures_count_and_duration_is_enforced(self):
        report = self.report()
        self.assertEqual(report['base']['n'], 1)
        self.assertEqual(report['adapter']['primary_endpoint'], 1)
        self.render['duration_seconds'] = 4
        self.assertEqual(self.report()['adapter']['primary_endpoint'], 0)

    def test_reject_stale_review(self):
        self.review['video_sha256'] = 'f'*64
        with self.assertRaisesRegex(ValueError, 'invalid review'):
            self.report()

    def test_reject_missing_or_duplicate_arm(self):
        for rows in (self.rows[1:], self.rows + self.rows):
            write_jsonl(self.paths[0], rows)
            with self.assertRaises(ValueError):
                self.report()
