import json
import unittest
from grounded import training_rows, negative, unpack, fresh, solve


class GroundedTest(unittest.TestCase):
    def test_preference_faults_and_split_integrity(self):
        seen = set()
        for row in training_rows():
            good = row['program']
            key = json.dumps([good['op'],good['args']])
            self.assertNotIn(key,seen)
            seen.add(key)
            self.assertEqual(unpack(json.dumps(negative(row))), (good,row['plan'],False))
        self.assertGreater(len(seen),130)
        for case in fresh():
            self.assertNotIn(json.dumps([case['op'],case['args']]),seen)

    def test_numerical_oracles(self):
        self.assertEqual(solve('draw',['red',4,'blue',6,'red','blue',False])[0]['trace'],['2/3'])
        self.assertEqual(solve('fit',[[[0,1],[1,-1]],[[0,2],[1,0]]])[0]['trace'],['10','5'])
        self.assertEqual(solve('reverse',[['C','P']])[0]['trace'],['P','C'])
        self.assertEqual(solve('route',['K','T',[['K','T',6],['K','Z',2],['Z','T',3]]])[0]['trace'],['5'])
        with self.assertRaises(ValueError):
            solve('scale',[3,100000])
