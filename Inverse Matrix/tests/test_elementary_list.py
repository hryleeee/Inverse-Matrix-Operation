"""Tests for the 'Accumulated Elementary Matrices' subsection of Step 5."""
import os
import random
import re
import sys
import unittest
from fractions import Fraction as F
from html import unescape

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app import (app, elementary_matrices_html, invert_with_elementary_matrices,  # noqa: E402
                 parse_matrix)

def items_of(html):
    """The markup of each E_i entry (entries contain nested <li>s, so split, don't match)."""
    return html.split('<li class="elem-item">')[1:]


def run_for(rows):
    return invert_with_elementary_matrices(parse_matrix(rows))


def listed(html):
    """[(label, operation text, matrix as exact strings), ...] in display order."""
    out = []
    for item in items_of(html):
        label = re.search(r'<span class="op-num">(E\d+)</span>', item).group(1)
        op = unescape(re.search(r'<span class="sol-expr">(.*?)</span>', item).group(1))
        table = re.search(r'data-role="elem\d+".*?</table>', item, re.S).group(0)
        rows = [[unescape(td) for td in re.findall(r'<td[^>]*>(.*?)</td>', tr)]
                for tr in re.findall(r'<tr>(.*?)</tr>', table)]
        out.append((label, op, rows))
    return out


class AccumulatedElementaryMatrices(unittest.TestCase):
    def check(self, rows):
        run = run_for(rows)
        items = listed(elementary_matrices_html(run))
        # Every generated E_i appears exactly once, in chronological order.
        self.assertEqual([label for label, _, _ in items], [f'E{s["index"]}' for s in run['steps']])
        for (label, op, matrix), step in zip(items, run['steps']):
            self.assertEqual(op, step['description'])  # the row operation that produced it
            self.assertEqual([[F(x) for x in r] for r in matrix], step['e'])  # the solver's exact values
        return run, items

    def test_swap_scale_and_replacement(self):
        run, items = self.check([['0', '2', '1'], ['1', '0', '3'], ['2', '1', '0']])
        ops = [op for _, op, _ in items]
        self.assertIn('↔', ops[0])
        self.assertTrue(any(s['op'] == 'scale' for s in run['steps']))
        self.assertTrue(any(s['op'] == 'add' for s in run['steps']))
        # Fractions stay exact (e.g. the 1/2 and -2/13 scale factors).
        cells = {x for _, _, m in items for r in m for x in r}
        self.assertIn('1/2', cells)
        self.assertIn('-2/13', cells)

    def test_running_example(self):
        _, items = self.check([['2', '1'], ['5', '3']])
        self.assertEqual([m for _, _, m in items],
                         [[['1/2', '0'], ['0', '1']], [['1', '0'], ['-5', '1']],
                          [['1', '0'], ['0', '2']], [['1', '-1/2'], ['0', '1']]])

    def test_sizes_1_to_10(self):
        rng = random.Random(5)
        for n in range(1, 11):
            with self.subTest(n=n):
                self.check([[str(rng.randint(-9, 9)) for _ in range(n)] for _ in range(n)])

    def test_identity_has_no_elementary_matrices(self):
        html = elementary_matrices_html(run_for([['1', '0'], ['0', '1']]))
        self.assertEqual(listed(html), [])
        self.assertIn('no elementary matrices were generated', html)

    def test_singular_lists_only_operations_performed(self):
        run, items = self.check([['1', '2', '3'], ['4', '5', '6'], ['7', '8', '9']])
        self.assertEqual(len(items), len(run['steps']))
        html = elementary_matrices_html(run)
        self.assertIn('stopped at column 3', html)
        self.assertEqual(listed(elementary_matrices_html(run_for([['0', '0'], ['0', '0']]))), [])

    def test_subsection_is_in_step_5_html(self):
        d = app.test_client().post('/calculate', json={'matrix': [['2', '1'], ['5', '3']]}).get_json()
        html = d['solution_html']
        self.assertIn('Accumulated Elementary Matrices', html)
        # Placed after the step list and before the conclusion.
        self.assertLess(html.index('</ol>'), html.index('Accumulated Elementary Matrices'))
        self.assertLess(html.index('Accumulated Elementary Matrices'), html.index('Conclusion'))
        self.assertEqual(html.count('<li class="elem-item">'), d['step_count'])

    def test_calculations_in_steps_and_under_each_e(self):
        d = app.test_client().post('/calculate', json={'matrix': [['2', '1'], ['5', '3']]}).get_json()
        html = d['solution_html']
        steps_part, elem_part = html.split('Accumulated Elementary Matrices', 1)
        # Steps show each step's row arithmetic (as in the original layout) ...
        self.assertEqual(steps_part.count('class="calc"'), 4)
        self.assertIn('2 ÷ 2', steps_part)
        # ... while the row × column products live only in the elementary-matrix list.
        self.assertNotIn('class="calc-lines"', steps_part)
        items = items_of(elem_part.split('Conclusion')[0])
        self.assertEqual(len(items), 4)
        for item in items:
            self.assertIn('class="calc"', item)        # row arithmetic
            self.assertIn('class="calc-lines"', item)  # E_i × A_(i-1) row by column
        # E1 = (1/2) R1 on [[2, 1], [5, 3]]: 2 ÷ 2 = 1, 1 ÷ 2 = 1/2.
        self.assertIn('2 ÷ 2', items[0])
        self.assertIn('1 ÷ 2', items[0])
        # E2 = R2 − 5 R1: 5 − 5 × 1 = 0.
        self.assertIn('5 − 5 × 1', items[1])


if __name__ == '__main__':
    unittest.main()
