import json
import unittest
from director import compile_scene, parse
from director_data import candidates, HELD


class DirectorTests(unittest.TestCase):
    def test_round_trip_and_repair(self):
        pool = list(candidates())
        self.assertEqual(len({r['prompt'] for r in pool}),180)
        self.assertEqual(sum(r['family'] in HELD for r in pool),36)
        for row in pool:
            raw = json.dumps(row['plan'])
            wrapped = '```json\n'+raw+'\n```'
            with self.assertRaises(ValueError):
                parse(wrapped)
            code = compile_scene(parse(wrapped,repair=True))
            self.assertEqual(row['code'],code)
            compile(code,'lesson','exec')

    def test_refuse_invalid_graphics(self):
        for kind, values in [('plot',[1,2,[0]]),('bars',[float('nan')]),('dots',['unknown']),('python',['text'])]:
            plan = next(candidates())['plan']
            plan['shots'][0][:2] = [kind,values]
            with self.assertRaises(ValueError):
                parse(json.dumps(plan),repair=True)
