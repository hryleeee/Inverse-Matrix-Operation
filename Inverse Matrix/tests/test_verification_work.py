"""Tests for the entry-by-entry verification work (multiplication_work in app.py)."""
import os
import random
import sys
import unittest
from fractions import Fraction as F

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app import app, identity, matmul, multiplication_work, parse_matrix  # noqa: E402


def post(rows):
    return app.test_client().post('/calculate', json={'matrix': rows}).get_json()


def frac(text):
    return F(text.replace('−', '-'))


class VerificationWork(unittest.TestCase):
    def check_payload(self, rows):
        d = post(rows)
        a, inv = parse_matrix(rows), [[F(x) for x in r] for r in d['inverse']]
        n = len(rows)
        v = d['verification']
        for key, product, (left, right) in (('right', v['right'], (a, inv)), ('left', v['left'], (inv, a))):
            work = v[key + '_work']
            # Every entry of the product has its own calculation, in row-major order.
            self.assertEqual([(w['row'], w['col']) for w in work],
                             [(i, j) for i in range(1, n + 1) for j in range(1, n + 1)])
            exact = matmul(left, right)
            for w in work:
                i, j = w['row'] - 1, w['col'] - 1
                self.assertEqual(F(w['value']), exact[i][j])          # same as the real product
                self.assertEqual(w['value'], product[i][j])           # same as the displayed matrix
                self.assertEqual(frac(w['products'].split(' ')[0]), left[i][0] * right[0][j])
                self.assertEqual(w['ok'], exact[i][j] == (1 if i == j else 0))
                self.assertEqual(w['terms'].count('×'), n)            # one product per term
            self.assertTrue(v[key + '_ok'])
        return d

    def test_running_example(self):
        d = self.check_payload([['2', '1'], ['5', '3']])
        right = d['verification']['right_work']
        self.assertEqual(right[0]['terms'], '2 × 3 + 1 × (−5)')
        self.assertEqual(right[0]['products'], '6 − 5')
        self.assertEqual(right[0]['value'], '1')
        self.assertEqual(d['verification']['left_work'][0]['terms'], '3 × 2 + (−1) × 5')

    def test_fractions_stay_exact(self):
        d = self.check_payload([['1/2', '1/3'], ['1/4', '1/5']])
        self.assertEqual(d['verification']['right_work'][0]['terms'], '(1/2) × 12 + (1/3) × (−15)')
        d = self.check_payload([['0', '2', '1'], ['1', '0', '3'], ['2', '1', '0']])
        self.assertIn('(−3/13)', d['verification']['right_work'][0]['terms'])

    def test_sizes(self):
        rng = random.Random(4)
        for n in (1, 2, 3, 4, 10):
            with self.subTest(n=n):
                while True:
                    rows = [[str(rng.randint(-9, 9)) for _ in range(n)] for _ in range(n)]
                    if post(rows)['invertible']:
                        break
                self.check_payload(rows)

    def test_identity(self):
        d = self.check_payload([['1', '0', '0'], ['0', '1', '0'], ['0', '0', '1']])
        self.assertEqual(d['step_count'], 0)

    def test_singular_has_no_verification(self):
        d = post([['1', '2'], ['2', '4']])
        self.assertFalse(d['invertible'])
        self.assertIsNone(d['verification'])

    def test_wrong_inverse_reports_the_discrepancy(self):
        a = parse_matrix([['2', '1'], ['5', '3']])
        wrong = [[F(3), F(-1)], [F(-5), F(3)]]  # (2,2) should be 2
        product, work = multiplication_work(a, wrong)
        self.assertNotEqual(product, identity(2))
        bad = [(w['row'], w['col'], w['value']) for w in work if not w['ok']]
        self.assertEqual(bad, [(1, 2, '1'), (2, 2, '4')])

    def test_old_fields_unchanged(self):
        v = post([['4', '7'], ['2', '6']])['verification']
        self.assertEqual(v['right'], [['1', '0'], ['0', '1']])
        self.assertTrue(v['right_ok'] and v['left_ok'])


if __name__ == '__main__':
    unittest.main()
