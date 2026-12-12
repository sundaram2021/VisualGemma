import unittest
from unittest.mock import patch
from review_v2 import calibrate, check, decide, FIELDS, MODELS


class DualReviewTest(unittest.TestCase):
    def setUp(self):
        self.ok = dict.fromkeys(FIELDS, True)
        self.ok.update(visible_answer='8', notes='eight tiles')

    def test_unanimity(self):
        votes = dict.fromkeys(MODELS, self.ok)
        self.assertEqual(decide(votes, '8'), 'accepted')
        self.assertEqual(decide(votes, '9'), 'rejected')
        votes[MODELS[1]] = dict(self.ok, layout=False)
        self.assertEqual(decide(votes, '8'), 'disputed')
        votes.pop(MODELS[1])
        self.assertEqual(decide(votes, '8'), 'incomplete')

    def test_exactly_one_vote(self):
        self.assertEqual(check([self.ok]),self.ok)
        for bad in ([], [self.ok,self.ok], [dict(self.ok, layout='false')]):
            with self.assertRaises(ValueError):
                check(bad)

    @patch('review_v2.ask')
    def test_rubber_stamp_fails_controls(self, ask):
        ask.return_value = self.ok
        anchors = [(dict(family=f, beats=[('','test')]*3, answer='8'), b'')
                   for f in ('linear-equation', 'middle-value')]
        self.assertFalse(calibrate(MODELS[0], anchors)['ok'])
