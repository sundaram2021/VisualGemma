import json
import unittest
from collections import Counter
from fractions import Fraction

from mining_v5 import candidates, classify


class SkillsTest(unittest.TestCase):
    def test_answers_and_negative_labels(self):
        rows=list(candidates())
        self.assertEqual(Counter(x['split'] for x in rows),{'train':48,'validation':12})
        self.assertEqual(len({x['prompt'] for x in rows}),60)
        for row in rows:
            p=row['program']
            a=p['args']
            result={
                'rate':lambda: Fraction(a[0]*a[2],a[1]),
                'discount':lambda: Fraction(a[0]*(100-a[1]),100),
                'seconds':lambda: sum(x*y for x,y in zip(a,[3600,60,1])),
                'fracadd':lambda: Fraction(*a[:2])+Fraction(*a[2:]),
                'trapezoid':lambda: Fraction(a[0]*a[2]+a[1]*a[2],2),
                'spread':lambda: max(x-y for x in a[0] for y in a[0]),
            }[p['op']]()
            self.assertEqual(Fraction(p['trace'][-1]),result)
            self.assertEqual(classify(json.dumps(p),p),'correct')
            wrong=dict(p,trace=p['trace'][:-1]+[str(result+1)])
            self.assertEqual(classify(json.dumps(wrong),p),'numeric_error')
            self.assertEqual(classify(json.dumps(dict(wrong,args=[])),p),'operands')

    def test_equivalent_fraction_not_negative(self):
        p=dict(op='rate',args=[1,2,1],trace=['1/2','1/2'])
        self.assertEqual(classify(json.dumps(dict(p,trace=['0.5','1/2'])),p),'ambiguous')
