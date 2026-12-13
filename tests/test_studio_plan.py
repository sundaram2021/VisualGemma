import json
import unittest
from studio_plan import plan,PROBABILITY,EXAMPLES
from studio_script import expand
from train_v6 import candidates,questions
from pipeline import digest


class StudioPlanTest(unittest.TestCase):
    def test_replacement_changes_answer(self):
        result=plan(PROBABILITY)
        self.assertEqual(result['program']['trace'],['4/7'])
        self.assertIn('corrected',result['source'])
        self.assertEqual(len(result['scenes']),24)
        self.assertEqual(plan(PROBABILITY.replace('without','with'))['program']['trace'],['1/2'])
        with self.assertRaises(ValueError):
            expand(dict(result['program'],trace=['1/2']))

    def test_all_operators_and_blind_isolation(self):
        from v5_protocol import solve
        tests=questions()
        self.assertEqual(len(tests),56)
        excluded={digest([t['op'],t['args']]) for t in tests}
        for row in candidates():
            self.assertNotIn(digest([row['family'],row['program']['args']]),excluded)
        for t in tests:
            program,_=solve(t['op'],t['args'])
            self.assertTrue(expand(program))
