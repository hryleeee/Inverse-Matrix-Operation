"""Entry-by-entry Gauss-Jordan walkthrough, built from the solver's own records.

The solver in app.py decides every row operation and records the matrices
before and after it.  This module makes no decision of its own: it replays
the recorded operations on the augmented matrix [A | I] and writes out, for
every entry an operation touches, the substitution and the arithmetic that
produce the new value.  Every written result is compared with the solver's
matrices (WalkthroughError on a mismatch), so the explanation cannot disagree
with the computation.

The result is JSON-ready: numbers are exact strings such as '-5/2', rows and
columns are 1-based (as a student reads them), and augmented columns run from
1 to 2n (columns n+1 ... 2n are the right-hand side, which starts as I).
"""
from fractions import Fraction
from math import gcd


class WalkthroughError(ArithmeticError):
    """Raised if a written-out calculation disagrees with the solver."""


def check(condition, message):
    if not condition:
        raise WalkthroughError(message)


# ---------------------------------------------------------------------------
# Writing arithmetic out
# ---------------------------------------------------------------------------

def text(n):
    """Exact representation: '3', '-5/2'."""
    return str(n)


def factor(n):
    """A number inside a multiplication: negatives and fractions in parentheses."""
    s = text(n)
    return f'({s})' if n < 0 or n.denominator != 1 else s


def operand(n):
    """A number after + or -: negatives in parentheses, so '3 - (-2)' is unambiguous."""
    s = text(n)
    return f'({s})' if n < 0 else s


def lcm(a, b):
    return a * b // gcd(a, b)


def dedupe(lines):
    out = []
    for line in lines:
        if not out or out[-1] != line:
            out.append(line)
    return out


def product_chain(k, b):
    """The expressions that follow 'k × b =', ending with the exact product.

    3 × 2          -> ['6']
    (1/2) × 4      -> ['(1 × 4)/2', '4/2', '2']
    (1/2) × (3/4)  -> ['(1 × 3)/(2 × 4)', '3/8']
    """
    p = k * b
    if k == 0 or b == 0 or (k.denominator == 1 and b.denominator == 1):
        return [text(p)]
    num = f'{factor(Fraction(k.numerator))} × {factor(Fraction(b.numerator))}'
    dens = [d for d in (k.denominator, b.denominator) if d != 1]
    den = ' × '.join(str(d) for d in dens)
    if len(dens) > 1:
        den = f'({den})'
    raw = f'{k.numerator * b.numerator}/{k.denominator * b.denominator}'
    return dedupe([f'({num})/{den}', raw, text(p)])


def combine(a, sign, q):
    """The expressions for a + q (sign=+1) or a - q (sign=-1), ending with the result.

    5 - 4          -> ['5 - 4', '1']
    3 - (-2)       -> ['3 - (-2)', '3 + 2', '5']
    3/4 - 1/2      -> ['3/4 - 1/2', '3/4 - 2/4', '(3 - 2)/4', '1/4']
    """
    result = a + sign * q
    op = '+' if sign > 0 else '-'
    lines = [f'{text(a)} {op} {operand(q)}']
    if q < 0:  # a - (-q) = a + q  and  a + (-q) = a - q
        sign, q = -sign, -q
        op = '+' if sign > 0 else '-'
        lines.append(f'{text(a)} {op} {text(q)}')
    if a != 0 and q != 0 and (a.denominator != 1 or q.denominator != 1):
        d = lcm(a.denominator, q.denominator)
        an, qn = a.numerator * (d // a.denominator), q.numerator * (d // q.denominator)
        if a.denominator != d or q.denominator != d:
            lines.append(f'{an}/{d} {op} {qn}/{d}')
        lines.append(f'({an} {op} {qn})/{d}')
        lines.append(f'{an + sign * qn}/{d}')
    lines.append(text(result))
    return dedupe(lines)


def sum_of_terms(products):
    """The expressions that follow a row-by-column substitution, ending with the sum."""
    lines = [' + '.join([text(products[0])] + [operand(p) for p in products[1:]])]
    signed = text(products[0]) + ''.join(
        f' - {text(-p)}' if p < 0 else f' + {text(p)}' for p in products[1:])
    lines.append(signed)
    nonzero = [p for p in products if p != 0]
    if len(nonzero) > 1 and any(p.denominator != 1 for p in nonzero):
        d = 1
        for p in nonzero:
            d = lcm(d, p.denominator)
        nums = [p.numerator * (d // p.denominator) for p in nonzero]
        inner = str(nums[0]) + ''.join(f' - {-x}' if x < 0 else f' + {x}' for x in nums[1:])
        lines.append(f'({inner})/{d}')
        lines.append(f'{sum(nums)}/{d}')
    lines.append(text(sum(products, Fraction(0))))
    return dedupe(lines)


# ---------------------------------------------------------------------------
# Per-entry records
# ---------------------------------------------------------------------------

def add_entry(c, a, b, m):
    """R_t <- R_t + m R_s, column c: a is R_t's entry, b is R_s's entry."""
    sign, k = (-1, -m) if m < 0 else (1, m)
    op = '+' if sign > 0 else '-'
    p = k * b
    if k == 1:
        substitution, product_work = f'{text(a)} {op} {operand(b)}', None
    else:
        substitution = f'{text(a)} {op} {factor(k)} × {factor(b)}'
        product_work = ' = '.join([f'{factor(k)} × {factor(b)}'] + product_chain(k, b))
    work = combine(a, sign, p)
    if work[0] == substitution:
        work = work[1:]
    new = a + m * b
    check(work[-1] == text(new), 'written arithmetic does not reach the new value')
    return {'col': c + 1, 'old': text(a), 'src': text(b), 'product': text(p), 'new': text(new),
            'changed': new != a, 'substitution': substitution, 'product_work': product_work,
            'work': work}


def scale_entry(c, a, k):
    """R_t <- k R_t, column c: a is R_t's entry."""
    new = k * a
    work = product_chain(k, a)
    check(work[-1] == text(new), 'written arithmetic does not reach the new value')
    return {'col': c + 1, 'old': text(a), 'new': text(new), 'changed': new != a,
            'substitution': f'{factor(k)} × {factor(a)}', 'work': work}


# ---------------------------------------------------------------------------
# Plain-language purpose and outcome of each operation
# ---------------------------------------------------------------------------

def plain(n):
    return text(n).replace('-', '−')


def purpose_text(op, t, s, col, before, k):
    r, c = t + 1, col + 1
    if op == 'swap':
        return (f'The pivot position ({c}, {c}) holds 0, and a pivot can never be 0: we could not '
                f'divide by it to make a 1. Row {s + 1} has the nonzero number '
                f'{plain(before[s][col])} in column {c}, so exchanging rows {r} and {s + 1} moves it '
                'onto the diagonal. A swap only changes the order of the rows; it does not change '
                'what they say.')
    if op == 'scale':
        p = before[t][col]
        return (f'The pivot at position ({c}, {c}) is {plain(p)}, but the identity matrix needs a 1 '
                f'there. Multiplying row {r} by {plain(k)} gives {plain(p)} × {plain(k)} = 1. Every '
                'entry of the row is multiplied by the same number, so the row keeps its meaning.')
    v = before[t][col]
    how = (f'subtracting {plain(v) + " × " if v != 1 else ""}row {s + 1}' if v > 0
           else f'adding {plain(-v) + " × " if v != -1 else ""}row {s + 1}')
    return (f'Position ({r}, {c}) holds {plain(v)}, but the identity matrix has 0 everywhere off the '
            f'diagonal. Row {s + 1} has a 1 in column {c} (the pivot), so {how} cancels it: '
            f'{plain(v)} − {plain(v)} × 1 = 0. Row {s + 1} is only read, never changed, so the pivot '
            'stays in place.')


def column_done(state, col, n):
    return all(state[r][col] == (1 if r == col else 0) for r in range(n))


def outcome_text(op, t, s, col, after, n):
    r, c = t + 1, col + 1
    if op == 'swap':
        out = (f'Rows {r} and {s + 1} have traded places. The pivot position ({c}, {c}) now holds '
               f'{plain(after[t][col])}.')
    elif op == 'scale':
        out = f'The pivot at position ({c}, {c}) is now 1.'
    else:
        out = f'Position ({r}, {c}) is now 0.'
    if column_done(after, col, n):
        out += (f' Column {c} of the left side now matches column {c} of the identity matrix: '
                f'1 on the diagonal and 0 everywhere else.')
    return out


# ---------------------------------------------------------------------------
# The walkthrough
# ---------------------------------------------------------------------------

def strings(matrix):
    return [[text(v) for v in row] for row in matrix]


def build_walkthrough(a, run):
    n = len(a)
    ident = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    steps = run['steps']
    states = [[a[r] + ident[r] for r in range(n)]]
    for step in steps:
        states.append([step['after'][r] + step['product'][r] for r in range(n)])

    # history[r][c]: every value position (r, c) of [A | I] has held, oldest first.
    history = [[[{'op': 0, 'value': text(states[0][r][c])}] for c in range(2 * n)] for r in range(n)]

    operations = []
    for step in steps:
        i, op = step['index'], step['op']
        before, after = states[i - 1], states[i]
        t, s, m, col = step['target'], step['source'], step['multiplier'], step['column']
        record = {'index': i, 'type': op, 'label': step['description'], 'explanation': step['explanation'],
                  'target': t + 1, 'source': s + 1 if s is not None else None,
                  'multiplier': text(m) if m is not None else None, 'column': col + 1,
                  'before': i - 1, 'after': i}
        if op == 'swap':
            for c in range(2 * n):
                check(after[t][c] == before[s][c] and after[s][c] == before[t][c], 'swap mismatch')
            record['rows'] = {'target': [text(v) for v in before[t]], 'source': [text(v) for v in before[s]]}
            for c in range(2 * n):
                for row, other in ((t, s), (s, t)):
                    history[row][c].append({'op': i, 'value': text(after[row][c]), 'moved_from': other + 1,
                                            'changed': after[row][c] != before[row][c]})
        else:
            if op == 'scale':
                record['k'] = text(m)
                record['pivot'] = text(before[t][col])
                entries = [scale_entry(c, before[t][c], m) for c in range(2 * n)]
            else:
                check(before[s][col] == 1, 'elimination must use a pivot equal to 1')
                record['k'] = text(abs(m))
                record['sign'] = '-' if m < 0 else '+'
                record['eliminated'] = text(before[t][col])
                entries = [add_entry(c, before[t][c], before[s][c], m) for c in range(2 * n)]
            for c, entry in enumerate(entries):
                check(Fraction(entry['new']) == after[t][c], 'entry result differs from the solver')
                history[t][c].append({'op': i, 'value': entry['new'], 'expr': entry['substitution'],
                                      'changed': entry['changed']})
            record['entries'] = entries
        unchanged = [r for r in range(n) if r not in step['affected']]
        for r in unchanged:
            check(after[r] == before[r], 'a row outside the operation changed')
        record['unchanged_rows'] = [r + 1 for r in unchanged]
        record['purpose'] = purpose_text(op, t, s, col, before, m)
        record['outcome'] = outcome_text(op, t, s, col, after, n)
        record['column_done'] = column_done(after, col, n)
        operations.append(record)

    for r in range(n):
        for c in range(2 * n):
            check(Fraction(history[r][c][-1]['value']) == states[-1][r][c], 'history does not end at the final state')

    pivots = []
    for p in run['pivots']:
        info = {'column': p['column'] + 1, 'row': p['row'] + 1 if p['row'] is not None else None,
                'candidates': [{'row': r + 1, 'value': text(v)} for r, v in p['candidates']],
                'first_step': p['first_step']}
        if p['row'] is not None:
            info.update({'value': text(p['value']), 'swap': p['row'] != p['column'], 'scale': p['value'] != 1,
                         'others': [{'row': r + 1, 'value': text(v)} for r, v in p['others']],
                         'last_step': p['last_step']})
        pivots.append(info)

    swaps = sum(1 for step in steps if step['op'] == 'swap')
    determinant = {'value': text(run['determinant']), 'swaps': swaps,
                   'pivots': [text(p['value']) for p in run['pivots'] if 'value' in p]}
    if n == 2:
        products = [a[0][0] * a[1][1], a[0][1] * a[1][0]]
        determinant['two_by_two'] = {
            'substitution': f'{factor(a[0][0])} × {factor(a[1][1])} - {factor(a[0][1])} × {factor(a[1][0])}',
            'work': combine(products[0], -1, products[1]),
        }
        check(Fraction(determinant['two_by_two']['work'][-1]) == run['determinant'], '2×2 determinant mismatch')

    verification = None
    if run['invertible']:
        inv = run['inverse']
        verification = []
        for i in range(n):
            for j in range(n):
                terms = [(a[i][k], inv[k][j]) for k in range(n)]
                products = [x * y for x, y in terms]
                work = sum_of_terms(products)
                value = sum(products, Fraction(0))
                check(value == (1 if i == j else 0), 'A A^-1 is not the identity')
                verification.append({
                    'row': i + 1, 'col': j + 1,
                    'substitution': ' + '.join(f'{factor(x)} × {factor(y)}' for x, y in terms),
                    # Each multiplication written out on its own, so no product is skipped.
                    'products': [' = '.join([f'{factor(x)} × {factor(y)}'] + product_chain(x, y))
                                 for x, y in terms],
                    'work': work, 'value': text(value),
                })

    return {
        'size': n,
        'invertible': run['invertible'],
        'failure_column': run['failure_column'],
        'matrix': strings(a),
        'states': [strings(state) for state in states],
        'pivots': pivots,
        'determinant': determinant,
        'operations': operations,
        'history': history,
        'verification': verification,
        'inverse': strings(run['inverse']) if run['invertible'] else None,
    }
