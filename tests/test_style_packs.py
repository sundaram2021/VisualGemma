import unittest
from style_packs import STYLES, infer, options


class StylePackTest(unittest.TestCase):
    def test_infer_rules(self):
        self.assertEqual(infer('What is the chance of blue on the second draw?'), 'night-market')
        self.assertEqual(infer('Explain fractions for kids'), 'kids-bright')
        self.assertEqual(infer('A homework problem about ratios'), 'classroom-photo')
        self.assertEqual(infer('The ocean documentary about tides'), 'documentary')
        self.assertEqual(infer('Add 1/3 and 1/4'), 'classroom-photo')
        self.assertEqual(infer('anything', 'documentary'), 'documentary')
        with self.assertRaises(ValueError):
            infer('x', 'bogus')

    def test_options_are_copies(self):
        opts = options()
        self.assertEqual([o['name'] for o in opts], list(STYLES))
        opts[0]['palette']['bg'] = '#000000'
        self.assertNotEqual(STYLES['night-market']['palette']['bg'], '#000000')
