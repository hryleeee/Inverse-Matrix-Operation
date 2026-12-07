"""Tests for the entry-by-entry walkthrough (walkthrough.py).

Run with:  python -m unittest discover -s tests
Regenerate the browser fixture with:  python tests/test_walkthrough.py --write-fixture
"""
import json
import os
import random
import sys
import unittest
from fractions import Fraction as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from app import app, invert_with_elementary_matrices, parse_matrix  # noqa: E402
from walkthrough import build_walkthrough, combine, product_chain, sum_of_terms  # noqa: E402

FIXTURE = os.path.join(ROOT, 'tests', 'fixtures', 'walkthrough.json')
FIXTURE_MATRICES = {
    'running': [['2', '1'], ['5', '3']],
    'swap': [['0', '2', '1'], ['1', '0', '3'], ['2', '1', '0']],
    'singular': [['1', '2', '3'], ['4', '5', '6'], ['7', '8', '9']],
    'identity': [['1', '0'], ['0', '1']],
}


def walk(rows):
    a = parse_matrix(rows)
    return build_walkthrough(a, invert_with_elementary_matrices(a))


def fixture_data():
    return {name: walk(rows) for name, rows in FIXTURE_MATRICES.items()}


class Arithmetic(unittest.TestCase):
    def test_subtracting_a_negative_becomes_addition(self):
        self.assertEqual(combine(F(3), -1, F(-2)), ['3 - (-2)', '3 + 2', '5'])

    def test_adding_a_negative_becomes_subtraction(self):
        self.assertEqual(combine(F(3), 1, F(-2)), ['3 + (-2)', '3 - 2', '1'])

    def test_fractions_get_a_common_denominator(self):
        self.assertEqual(combine(F(3, 4), -1, F(1, 2)), ['3/4 - 1/2', '3/4 - 2/4', '(3 - 2)/4', '1/4'])
        self.assertEqual(combine(F(3, 4), -1, F(2, 4)), ['3/4 - 1/2', '3/4 - 2/4', '(3 - 2)/4', '1/4'])

    def test_zero_stays_zero(self):
        self.assertEqual(combine(F(0), -1, F(0)), ['0 - 0', '0'])
        self.assertEqual(product_chain(F(2), F(0)), ['0'])

    def test_products(self):
        self.assertEqual(product_chain(F(-2), F(3)), ['-6'])
        self.assertEqual(product_chain(F(1, 2), F(4)), ['(1 × 4)/2', '4/2', '2'])
        self.assertEqual(product_chain(F(1, 2), F(3, 4)), ['(1 × 3)/(2 × 4)', '3/8'])

    def test_sum_of_terms(self):
        self.assertEqual(sum_of_terms([F(6), F(-5)]), ['6 + (-5)', '6 - 5', '1'])


class RunningExample(unittest.TestCase):
    """The 2 × 2 example from the specification: R2 → R2 − 5 R1 on [A | I]."""

    def setUp(self):
        self.w = walk(FIXTURE_MATRICES['running'])

    def test_augmented_start(self):
        self.assertEqual(self.w['states'][0], [['2', '1', '1', '0'], ['5', '3', '0', '1']])

    def test_every_entry_of_the_row_is_explained(self):
        op = self.w['operations'][1]
        self.assertEqual((op['type'], op['target'], op['source'], op['k'], op['sign']), ('add', 2, 1, '5', '-'))
        self.assertEqual([e['col'] for e in op['entries']], [1, 2, 3, 4])
        first, second, _, last = op['entries']
        self.assertEqual((first['old'], first['substitution'], first['work'], first['new']),
                         ('5', '5 - 5 × 1', ['5 - 5', '0'], '0'))
        self.assertEqual(second['work'], ['3 - 5/2', '6/2 - 5/2', '(6 - 5)/2', '1/2'])
        self.assertEqual(second['product_work'], '5 × (1/2) = (5 × 1)/2 = 5/2')
        self.assertFalse(last['changed'])  # 1 - 5 × 0 = 1
        self.assertEqual(op['unchanged_rows'], [1])

    def test_scale_explains_each_entry(self):
        op = self.w['operations'][0]
        self.assertEqual(op['type'], 'scale')
        self.assertEqual([e['new'] for e in op['entries']], ['1', '1/2', '1/2', '0'])
        self.assertEqual(op['entries'][0]['substitution'], '(1/2) × 2')

    def test_history_is_kept(self):
        h = self.w['history'][1][0]  # position (2, 1)
        self.assertEqual(h[0], {'op': 0, 'value': '5'})
        self.assertEqual((h[1]['op'], h[1]['expr'], h[1]['value']), (2, '5 - 5 × 1', '0'))

    def test_verification_every_entry(self):
        v = self.w['verification']
        self.assertEqual(len(v), 4)
        self.assertEqual(v[0]['substitution'], '2 × 3 + 1 × (-5)')
        self.assertEqual(v[0]['work'], ['6 + (-5)', '6 - 5', '1'])
        self.assertEqual([x['value'] for x in v], ['1', '0', '0', '1'])

    def test_determinant(self):
        d = self.w['determinant']
        self.assertEqual(d['value'], '1')
        self.assertEqual(d['two_by_two']['substitution'], '2 × 3 - 1 × 5')


class Consistency(unittest.TestCase):
    def test_random_matrices(self):
        rng = random.Random(7)
        for _ in range(60):
            n = rng.randint(1, 5)
            rows = [[rng.choice([str(rng.randint(-6, 6)), f'{rng.randint(-5, 5)}/{rng.randint(1, 4)}', '0'])
                     for _ in range(n)] for _ in range(n)]
            w = walk(rows)  # raises WalkthroughError on any mismatch
            for op in w['operations']:
                before, after = w['states'][op['before']], w['states'][op['after']]
                for e in op.get('entries', []):
                    self.assertEqual(F(e['work'][-1]), F(after[op['target'] - 1][e['col'] - 1]))
                    self.assertEqual(F(e['old']), F(before[op['target'] - 1][e['col'] - 1]))
                for r in op['unchanged_rows']:
                    self.assertEqual(before[r - 1], after[r - 1])
            final = w['states'][-1]
            for r in range(n):
                for c in range(2 * n):
                    self.assertEqual(w['history'][r][c][-1]['value'], final[r][c])
            if w['invertible']:
                self.assertEqual([row[n:] for row in final], w['inverse'])
                self.assertTrue(all(v['value'] == ('1' if v['row'] == v['col'] else '0') for v in w['verification']))

    def test_swap_records_moves(self):
        w = walk(FIXTURE_MATRICES['swap'])
        op = w['operations'][0]
        self.assertEqual(op['type'], 'swap')
        self.assertEqual(op['rows']['target'], ['0', '2', '1', '1', '0', '0'])
        self.assertEqual(w['history'][0][0][1], {'op': 1, 'value': '1', 'moved_from': 2, 'changed': True})
        self.assertTrue(w['pivots'][0]['swap'])

    def test_singular(self):
        w = walk(FIXTURE_MATRICES['singular'])
        self.assertFalse(w['invertible'])
        self.assertIsNone(w['verification'])
        self.assertIsNone(w['pivots'][-1]['row'])
        self.assertEqual(w['failure_column'], 3)

    def test_identity_needs_no_operations(self):
        w = walk(FIXTURE_MATRICES['identity'])
        self.assertEqual(w['operations'], [])
        self.assertEqual(w['inverse'], [['1', '0'], ['0', '1']])

    def test_endpoint_adds_walkthrough_and_keeps_old_fields(self):
        d = app.test_client().post('/calculate', json={'matrix': FIXTURE_MATRICES['running']}).get_json()
        for key in ('inverse', 'solution_html', 'verification', 'determinant', 'step_count', 'walkthrough'):
            self.assertIn(key, d)
        self.assertEqual(d['walkthrough']['inverse'], d['inverse'])

    def test_browser_fixture_is_current(self):
        with open(FIXTURE, encoding='utf-8') as f:
            self.assertEqual(json.load(f), fixture_data(),
                             'Regenerate with: python tests/test_walkthrough.py --write-fixture')


if __name__ == '__main__':
    if '--write-fixture' in sys.argv:
        with open(FIXTURE, 'w', encoding='utf-8') as f:
            json.dump(fixture_data(), f, ensure_ascii=False, separators=(',', ':'))
    else:
        unittest.main()
