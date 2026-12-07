"""Inverse Calculator - inverse of a square matrix using explicit elementary matrices.

Method
------
Gauss-Jordan elimination where every row operation is written as an
elementary matrix E_i.  The same operation is applied to A and to a running
product P_i = E_i ... E_1 (which starts as I).  When A has been reduced to I:

    E_k ... E_2 E_1 A = I   =>   A^-1 = E_k ... E_2 E_1 = P_k

All arithmetic uses fractions.Fraction, so decimals such as 0.1 and fractions
such as 3/4 are represented exactly and singularity is decided exactly (no
floating-point tolerance is needed or used).
"""
import re
from math import gcd
from decimal import Decimal, localcontext
from fractions import Fraction
from html import escape

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

app = Flask(__name__)
# A 10x10 matrix of 32-character strings is about 4 KB of JSON; 64 KB leaves
# plenty of headroom while rejecting absurd payloads before they are parsed.
app.config['MAX_CONTENT_LENGTH'] = 64 * 1024

MAX_DIMENSION = 10
MIN_VALUE = -1000
MAX_VALUE = 1000
MAX_ENTRY_LENGTH = 32
DECIMAL_DIGITS = 6  # significant digits shown in the "Decimal" view
# Integer, finite decimal (5, -0.5, .5, 5.) or simple fraction (-3/4).
NUMBER_RE = re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+|\d+/\d+)$')


class InputError(Exception):
    """A user-facing validation problem (returned as HTTP 400)."""

    def __init__(self, title, message, remedy):
        super().__init__(message)
        self.title, self.message, self.remedy = title, message, remedy

    def to_dict(self):
        return {'title': self.title, 'message': self.message, 'remedy': self.remedy}


class VerificationError(ArithmeticError):
    """Raised if an internal correctness check fails (should never happen)."""


def verify(condition, message):
    # Explicit checks instead of `assert`, so they still run under `python -O`.
    if not condition:
        raise VerificationError(message)


# ---------------------------------------------------------------------------
# Number formatting
# ---------------------------------------------------------------------------

def number_text(n):
    """Exact representation: '3', '-5/2'."""
    return str(n)


def decimal_text(n, digits=DECIMAL_DIGITS):
    """Rounded decimal representation with `digits` significant digits.

    Uses Decimal (not float) so huge or tiny fractions never overflow.
    """
    if n.denominator == 1:
        return str(n.numerator)
    with localcontext() as ctx:
        ctx.prec = digits + 4
        value = Decimal(n.numerator) / Decimal(n.denominator)
    text = format(value, f'.{digits}g')
    if 'e' not in text and '.' in text:
        text = text.rstrip('0').rstrip('.')
    return text


# ---------------------------------------------------------------------------
# Input parsing / validation
# ---------------------------------------------------------------------------

def parse_number(value, row, col):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise InputError('Invalid matrix entry', f'Row {row}, column {col} must contain a number.',
                         'Enter a number such as 2, -0.5, or 3/4.')
    raw = str(value).strip()
    if raw == '':
        raise InputError('Empty matrix entry', f'Row {row}, column {col} is empty.',
                         'Fill in every cell of Matrix A.')
    if len(raw) > MAX_ENTRY_LENGTH or not NUMBER_RE.fullmatch(raw):
        raise InputError('Invalid matrix entry', f'Row {row}, column {col} contains an invalid number.',
                         'Use a whole number, decimal, or fraction such as 3/4.')
    try:
        n = Fraction(raw)
    except (ValueError, ZeroDivisionError, OverflowError):
        raise InputError('Invalid matrix entry', f'Row {row}, column {col} contains an invalid fraction.',
                         'Make sure any denominator is not zero.')
    if not MIN_VALUE <= n <= MAX_VALUE:
        raise InputError('Value out of range', f'Row {row}, column {col} is outside the allowed range.',
                         f'Enter a value between {MIN_VALUE} and {MAX_VALUE}.')
    return n


def parse_matrix(data):
    if not isinstance(data, list) or not data:
        raise InputError('Matrix A is missing', 'A matrix is required.', 'Fill in Matrix A.')
    n = len(data)
    if not 1 <= n <= MAX_DIMENSION:
        raise InputError('Invalid matrix size', f'A has {n} rows.',
                         f'Choose a square matrix between 1×1 and {MAX_DIMENSION}×{MAX_DIMENSION}.')
    result = []
    for r, row in enumerate(data, 1):
        if not isinstance(row, list) or len(row) != n:
            raise InputError('Matrix A must be square',
                             f'Row {r} must have {n} entries, since A has {n} rows.',
                             'Use the same number of rows and columns.')
        result.append([parse_number(value, r, c) for c, value in enumerate(row, 1)])
    return result


# ---------------------------------------------------------------------------
# Exact matrix algebra
# ---------------------------------------------------------------------------

def identity(n):
    return [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]


def matmul(a, b):
    return [[sum((a[i][k] * b[k][j] for k in range(len(b))), Fraction(0))
             for j in range(len(b[0]))] for i in range(len(a))]


def do_row_operation(matrix, op, target, source=None, multiplier=None):
    """Return a copy of `matrix` with one elementary row operation applied.

    swap:  R_target <-> R_source
    scale: R_target <- multiplier * R_target          (multiplier != 0)
    add:   R_target <- R_target + multiplier * R_source
    """
    result = [row[:] for row in matrix]
    if op == 'swap':
        result[target], result[source] = result[source], result[target]
    elif op == 'scale':
        result[target] = [multiplier * x for x in result[target]]
    elif op == 'add':
        result[target] = [x + multiplier * y for x, y in zip(result[target], result[source])]
    else:
        raise ValueError(f'Unknown row operation: {op}')
    return result


def row_operation_label(op, target, source=None, multiplier=None):
    r = target + 1
    if op == 'swap':
        return f'R{r} ↔ R{source + 1}'
    if op == 'scale':
        return f'R{r} ← ({plain_number(multiplier)}) R{r}'
    sign = '+' if multiplier >= 0 else '−'
    return f'R{r} ← R{r} {sign} ({number_text(abs(multiplier))}) R{source + 1}'


def plain_number(n):
    """Exact value with a typographic minus, for prose ('−5/2')."""
    return number_text(n).replace('-', '−')


def row_operation_explanation(op, target, source=None, multiplier=None, column=0):
    """The same row operation in plain language, for first-time users."""
    r, c = target + 1, column + 1
    if op == 'swap':
        return (f'Swap row {r} and row {source + 1}, because column {c} needs a nonzero '
                f'number on the diagonal.')
    if op == 'scale':
        pivot = 1 / multiplier
        if multiplier.denominator == 1:
            action = f'Multiply row {r} by {plain_number(multiplier)}'
        elif pivot.denominator == 1:
            action = f'Divide row {r} by {plain_number(pivot)}'
        else:
            action = f'Multiply row {r} by {plain_number(multiplier)}'
        return f'{action} so its diagonal entry becomes 1.'
    entry = -multiplier  # the value being cleared from row `target`
    times = '' if abs(entry) == 1 else f'{plain_number(abs(entry))} × '
    if entry > 0:
        action = f'Subtract {times}row {source + 1} from row {r}'
    else:
        action = f'Add {times}row {source + 1} to row {r}'
    return f'{action} to make the entry in column {c} zero.'


def invert_with_elementary_matrices(a):
    """Gauss-Jordan reduction with exact elementary matrices.

    Returns a dict with:
      invertible     bool
      inverse        P_k (list of Fractions) or None if singular
      determinant    exact det(A) (0 when singular)
      steps          list of {index, description, op, e, before, after, product, affected}
      reduced        the matrix A was reduced to
      failure_column 1-based column without a pivot (singular case only)

    det(A) is obtained from the same elimination: a swap flips the sign and
    scaling a pivot row by 1/p divides it by p, so det(A) = (-1)^swaps * prod(p).
    """
    n = len(a)
    left, product = [row[:] for row in a], identity(n)
    steps = []
    determinant = Fraction(1)

    def record(op, target, source=None, multiplier=None, column=0):
        nonlocal left, product
        before = left
        e = do_row_operation(identity(n), op, target, source, multiplier)
        updated_left = do_row_operation(left, op, target, source, multiplier)
        updated_product = do_row_operation(product, op, target, source, multiplier)
        # Applying the row operation must equal left-multiplying by E.
        verify(matmul(e, before) == updated_left, 'E_i A_{i-1} does not match the row operation')
        verify(matmul(e, product) == updated_product, 'E_i P_{i-1} does not match the row operation')
        left, product = updated_left, updated_product
        steps.append({
            'index': len(steps) + 1,
            'op': op,
            'description': row_operation_label(op, target, source, multiplier),
            'explanation': row_operation_explanation(op, target, source, multiplier, column),
            'e': e, 'before': before, 'after': left, 'product': product,
            'affected': (target, source) if op == 'swap' else (target,),
            # Raw parameters (0-based rows), used to write out each step's arithmetic.
            'target': target, 'source': source, 'multiplier': multiplier,
        })

    for pivot_col in range(n):
        # Exact arithmetic: any nonzero entry is a valid pivot.
        pivot_row = next((r for r in range(pivot_col, n) if left[r][pivot_col] != 0), None)
        if pivot_row is None:
            return {'invertible': False, 'inverse': None, 'determinant': Fraction(0),
                    'steps': steps, 'reduced': left, 'failure_column': pivot_col + 1}
        if pivot_row != pivot_col:
            record('swap', pivot_col, source=pivot_row, column=pivot_col)
            determinant = -determinant
        pivot = left[pivot_col][pivot_col]
        determinant *= pivot
        if pivot != 1:
            record('scale', pivot_col, multiplier=1 / pivot, column=pivot_col)
        for row in range(n):
            if row != pivot_col and left[row][pivot_col] != 0:
                record('add', row, source=pivot_col, multiplier=-left[row][pivot_col], column=pivot_col)

    verify(left == identity(n), 'Final reduction is not the identity matrix')
    verify(matmul(product, a) == identity(n), 'Left inverse check A^-1 A = I failed')
    verify(matmul(a, product) == identity(n), 'Right inverse check A A^-1 = I failed')
    return {'invertible': True, 'inverse': product, 'determinant': determinant,
            'steps': steps, 'reduced': left, 'failure_column': None}


# ---------------------------------------------------------------------------
# HTML rendering of the step-by-step solution
# ---------------------------------------------------------------------------

def matrix_to_html(matrix, role='', affected=()):
    rows = []
    for r, row in enumerate(matrix):
        hl = f' data-hl="row-{r}"' if r in affected else ''
        cells = ''.join(f'<td{hl}>{escape(number_text(num))}</td>' for num in row)
        rows.append(f'<tr>{cells}</tr>')
    return (f'<div class="matrix-bracket" data-role="{escape(role)}">'
            f'<table class="matrix-table">{"".join(rows)}</table></div>')


def labeled_matrix(title, matrix, role='', affected=()):
    # `title` is trusted, internally generated markup (subscripts/superscripts).
    return ('<div class="labeled-matrix"><span class="matrix-label">' + title + ' =</span>'
            + matrix_to_html(matrix, role, affected) + '</div>')


def product_chain(k, limit):
    if k == 0:
        return 'I'
    if k <= limit:
        return ' '.join(f'E<sub>{j}</sub>' for j in range(k, 0, -1))
    return f'E<sub>{k}</sub> ··· E<sub>1</sub>'


OP_NAMES = {'swap': 'Swap rows', 'scale': 'Scale a row', 'add': 'Add a multiple of a row'}


def operand_text(n):
    """A number on the right of + − × ÷: negatives and fractions in parentheses."""
    s = plain_number(n)
    return f'({s})' if n < 0 or n.denominator != 1 else s


def lead_text(n):
    """A number on the left of × or ÷: fractions in parentheses ('(1/2) ÷ 2')."""
    s = plain_number(n)
    return f'({s})' if n.denominator != 1 else s


def calc_item(expression, result):
    return (f'<li><span class="calc-expr">{escape(expression)}</span> = '
            f'<b class="calc-result">{escape(plain_number(result))}</b></li>')


def row_calculations(step):
    """The arithmetic done on each entry of the changed row(s), e.g. 'Row 1: 2 ÷ 2 = 1, …'."""
    before, after, t = step['before'], step['after'], step['target']
    op, m = step['op'], step['multiplier']
    if op == 'swap':
        s = step['source']
        lines = [(f'Row {t + 1}', f'takes the old row {s + 1}: ',
                  ', '.join(plain_number(v) for v in after[t])),
                 (f'Row {s + 1}', f'takes the old row {t + 1}: ',
                  ', '.join(plain_number(v) for v in after[s]))]
        return ('<div class="calc"><p class="calc-title">What moved</p>'
                + ''.join(f'<p class="calc-row"><span class="calc-label">{label}</span>{escape(text)}'
                          f'<span class="calc-expr">[{escape(values)}]</span></p>' for label, text, values in lines)
                + '</div>')
    items = []
    if op == 'scale':
        divisor = 1 / m
        for x, y in zip(before[t], after[t]):
            if divisor.denominator == 1:  # "divide by 2" reads better than "multiply by 1/2"
                items.append(calc_item(f'{lead_text(x)} ÷ {operand_text(divisor)}', y))
            else:
                items.append(calc_item(f'{lead_text(x)} × {operand_text(m)}', y))
    else:
        s, k = step['source'], abs(m)
        sign = '+' if m > 0 else '−'
        for x, src, y in zip(before[t], before[step['source']], after[t]):
            term = operand_text(src) if k == 1 else f'{operand_text(k)} × {operand_text(src)}'
            items.append(calc_item(f'{plain_number(x)} {sign} {term}', y))
    if op == 'scale':
        how = 'each entry ' + (f'÷ {operand_text(1 / m)}' if (1 / m).denominator == 1 else f'× {operand_text(m)}')
    else:
        how = (f'row {t + 1} entry {sign} ' + ('' if k == 1 else f'{plain_number(k)} × ')
               + f'row {s + 1} entry, column by column')
    title = f'Row {t + 1} calculations <span class="calc-how">({escape(how)})</span>'
    return (f'<div class="calc"><p class="calc-title">{title}</p>'
            f'<ul class="calc-list">{"".join(items)}</ul></div>')


def product_calculations(step):
    """Row × column arithmetic of E_i · A_(i-1) for the row(s) that change."""
    e, before, i = step['e'], step['before'], step['index']
    n = len(e)
    lines = []
    for r in sorted(set(step['affected'])):
        for j in range(n):
            products = [e[r][k] * before[k][j] for k in range(n)]
            parts = ', '.join(f'{lead_text(e[r][k])} × {operand_text(before[k][j])} = {plain_number(p)}'
                              for k, p in enumerate(products))
            total = ' + '.join([plain_number(products[0])] + [operand_text(p) for p in products[1:]])
            value = sum(products, Fraction(0))
            lines.append(
                f'<li><span class="calc-label">Row {r + 1} of <var>E</var><sub>{i}</sub> × column {j + 1} of '
                f'<var>A</var><sub>{i - 1}</sub>:</span> <span class="calc-expr">{escape(parts)}</span> → '
                f'<span class="calc-expr">{escape(total)}</span> = <b class="calc-result">{escape(plain_number(value))}</b></li>')
    note = ('' if n == len(set(step['affected'])) else
            '<p class="sol-note">The other rows of <var>E</var><sub>' + str(i) + '</sub> are rows of the identity matrix, '
            'so they copy those rows of <var>A</var><sub>' + str(i - 1) + '</sub> unchanged.</p>')
    return ('<div class="calc"><p class="calc-title">Row × column calculations for the changed '
            + ('rows' if len(set(step['affected'])) > 1 else 'row') + '</p>'
            f'<ul class="calc-lines">{"".join(lines)}</ul>{note}</div>')


def elementary_matrices_html(run):
    """'Accumulated Elementary Matrices': every E_i the solver recorded, in the order applied.

    Reuses each step's stored `e` and notation; nothing is recomputed.
    """
    steps = run['steps']
    head = '<section class="elem-all" aria-labelledby="elem-all-title"><p class="sub-title" id="elem-all-title">Accumulated Elementary Matrices</p>'
    if not steps:
        return (head + '<p class="sol-note">No row operations were needed, so no elementary matrices were generated.</p>'
                '</section>')
    k = len(steps)
    if run['invertible']:
        intro = (f'All {k} elementary matrices used, in the order they were applied. They are listed '
                 f'<var>E</var><sub>1</sub> to <var>E</var><sub>{k}</sub>, but they multiply from the right to the left: '
                 f'<var>P</var><sub>{k}</sub> = {product_chain(k, 6)} = <var>A</var><sup>−1</sup>.')
    else:
        intro = (f'The {k} elementary {"matrix" if k == 1 else "matrices"} applied before the elimination stopped at '
                 f'column {run["failure_column"]}, in the order they were applied. Their product is not an inverse, '
                 'because <var>A</var> is singular.')
    items = ''.join(
        f'<li class="elem-item"><p class="elem-op"><span class="op-num">E{step["index"]}</span>'
        f'<span class="sol-expr">{escape(step["description"])}</span>'
        f'<span class="op-kind">{escape(step["explanation"])}</span></p>'
        '<div class="elem-body">'
        + labeled_matrix(f'<var>E</var><sub>{step["index"]}</sub>', step['e'], f'elem{step["index"]}', step['affected'])
        + '<div class="elem-work">'
        # How this E_i changes A_(i-1): the same per-entry arithmetic, then the
        # row × column products of E_i A_(i-1) on request.
        + row_calculations(step)
        + f'<details class="entry-details"><summary>Show <var>E</var><sub>{step["index"]}</sub> × '
          f'<var>A</var><sub>{step["index"] - 1}</sub> row by column</summary><div class="details-body">'
        + product_calculations(step)
        + '</div></details></div></div></li>' for step in steps)
    return head + f'<p class="sol-note">{intro}</p><ol class="elem-list" data-count="{k}">{items}</ol></section>'


def solution_to_html(a, run):
    """Server-rendered elimination log.

    Math symbols are wrapped in <var> so the stylesheet can typeset them as
    italic serif variables; numbers stay in the monospaced face.
    """
    if not run['steps']:
        parts = ['<p class="sol-note"><var>A</var> is already the identity matrix <var>I</var>, '
                 'so no row operations are needed.</p>']
    else:
        parts = [f'<ol class="sol-steps" data-count="{len(run["steps"])}">']
    for step in run['steps']:
        i, affected = step['index'], step['affected']
        # Each step is a collapsible row: plain-language sentence + notation in the
        # summary, the before/after matrices in the body.
        parts.append(
            f'<li class="sol-step" style="--i:{min(i, 14)}"><details class="step">'
            f'<summary class="sol-head"><span class="op-num">Step {i}</span>'
            f'<span class="step-text"><span class="step-plain">{escape(step["explanation"])}</span>'
            f'<span class="step-meta"><span class="sol-expr">{escape(step["description"])}</span>'
            f'<span class="op-kind">{OP_NAMES[step["op"]]}</span></span></span></summary>'
            '<div class="step-body"><div class="work">'
            + labeled_matrix(f'Before, <var>A</var><sub>{i - 1}</sub>', step['before'], f'before{i}', affected)
            + '<span class="equals" aria-label="becomes">→</span>'
            + labeled_matrix(f'After, <var>A</var><sub>{i}</sub>', step['after'], f'after{i}', affected)
            + '</div>' + row_calculations(step)
            + '<details class="entry-details"><summary>Show as matrix multiplication '
            f'(<var>E</var><sub>{i}</sub> and running product <var>P</var><sub>{i}</sub>)</summary>'
            '<div class="details-body"><div class="work">'
            + labeled_matrix(f'<var>E</var><sub>{i}</sub>', step['e'], f'e{i}', affected)
            + labeled_matrix(f'<var>P</var><sub>{i}</sub> = {product_chain(i, 4)}', step['product'], f'product{i}', affected)
            + '</div><p class="sol-note">Multiplying <var>A</var><sub>' + str(i - 1) + '</sub> on the left by '
            f'<var>E</var><sub>{i}</sub> performs this row operation. After the last step, '
            '<var>P</var> is the inverse.</p></div></details></div></details></li>')
    if run['steps']:
        parts.append('</ol>')
    parts.append(elementary_matrices_html(run))
    if run['invertible']:
        k = len(run['steps'])
        chain = product_chain(k, 6)
        proof = (f'{chain} <var>A</var> = <var>I</var> &nbsp;⇒&nbsp; <var>A</var><sup>−1</sup> = {chain}' if k
                 else '<var>A</var> = <var>I</var> &nbsp;⇒&nbsp; <var>A</var><sup>−1</sup> = <var>I</var>')
        parts.append(
            '<div class="sol-final"><p class="sub-title">Conclusion</p>'
            '<p>The steps turned <var>A</var> into the identity matrix <var>I</var>. Doing the same steps to '
            '<var>I</var> produces the inverse:</p>'
            f'<p class="proof-formula">{proof}</p></div>')
    else:
        parts.append(
            '<div class="sol-final singular"><p class="sub-title">Conclusion: no pivot in column '
            f'{run["failure_column"]}</p>'
            f'<p>Column {run["failure_column"]} has only zeros on and below the diagonal, so no step can put a 1 there. '
            '<var>A</var> cannot be turned into <var>I</var>: it is singular (det <var>A</var> = 0) and has no inverse.</p>'
            '<div class="work">'
            + labeled_matrix('Reduced <var>A</var>', run['reduced'], 'reduced')
            + '</div></div>')
    return ''.join(parts)


def multiplication_work(left, right):
    """left × right computed entry by entry, with the arithmetic of each entry.

    Returns (product, work). `product` is the exact matrix (same sum of products
    as `matmul`); `work` lists, for every position (i, j):
      terms     'row i of left × column j of right' with the numbers substituted
      products  the products added together ('6 − 5')
      value     the exact entry, expected (its value in I) and ok (value == expected)
    """
    product, work = [], []
    for i, row in enumerate(left):
        out = []
        for j in range(len(right[0])):
            pairs = [(row[k], right[k][j]) for k in range(len(right))]
            products = [x * y for x, y in pairs]
            value = sum(products, Fraction(0))
            expected = Fraction(int(i == j))
            work.append({
                'row': i + 1, 'col': j + 1,
                'terms': ' + '.join(f'{lead_text(x) if k == 0 else operand_text(x)} × {operand_text(y)}'
                                    for k, (x, y) in enumerate(pairs)),
                'products': plain_number(products[0]) + ''.join(
                    f' − {plain_number(-p)}' if p < 0 else f' + {plain_number(p)}' for p in products[1:]),
                'value': number_text(value), 'expected': number_text(expected), 'ok': value == expected,
            })
            out.append(value)
        product.append(out)
    return product, work


def factored(matrix):
    """Write M as (1/d)·N with N integral, where d is the lcm of the denominators.

    Returns None when d == 1 (already integral) or when N would be unwieldy.
    """
    d = 1
    for row in matrix:
        for v in row:
            d = d * v.denominator // gcd(d, v.denominator)
    if d == 1 or d > 10 ** 6:
        return None
    return {'denominator': str(d), 'matrix': [[str(int(v * d)) for v in row] for row in matrix]}


# ---------------------------------------------------------------------------
# HTTP layer
# ---------------------------------------------------------------------------

def error_response(title, message, remedy, status):
    return jsonify({'success': False, 'error': {'title': title, 'message': message, 'remedy': remedy}}), status


@app.route('/')
def index():
    return render_template('index.html', limits={
        'maxDimension': MAX_DIMENSION, 'minValue': MIN_VALUE, 'maxValue': MAX_VALUE,
        'maxEntryLength': MAX_ENTRY_LENGTH,
    })


@app.route('/calculate', methods=['POST'])
def calculate():
    try:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise InputError('No matrix submitted', 'No matrix data was received.',
                             'Enter Matrix A and press Find inverse.')
        a = parse_matrix(data.get('matrix'))
        run = invert_with_elementary_matrices(a)
        inverse = run['inverse']
        verification = None
        if inverse:
            # Recomputed here (independently of the checks inside the solver) so the
            # page can display both products and their exact comparison with I.
            # The row-by-column record is built from the same products that are
            # compared with I, so the displayed work always matches the verdict.
            right, right_work = multiplication_work(a, inverse)
            left, left_work = multiplication_work(inverse, a)
            verification = {
                'right': [[number_text(v) for v in row] for row in right],
                'left': [[number_text(v) for v in row] for row in left],
                'right_ok': right == identity(len(a)),
                'left_ok': left == identity(len(a)),
                'right_work': right_work,
                'left_work': left_work,
            }
        return jsonify({
            'verification': verification,
            'inverse_factored': factored(inverse) if inverse else None,
            'success': True,
            'invertible': run['invertible'],
            'size': len(a),
            'matrix': [[number_text(v) for v in row] for row in a],
            'inverse': [[number_text(v) for v in row] for row in inverse] if inverse else None,
            'inverse_decimal': [[decimal_text(v) for v in row] for row in inverse] if inverse else None,
            'determinant': number_text(run['determinant']),
            'determinant_decimal': decimal_text(run['determinant']),
            'step_count': len(run['steps']),
            'failure_column': run['failure_column'],
            'solution_html': solution_to_html(a, run),
        })
    except InputError as error:
        return jsonify({'success': False, 'error': error.to_dict()}), 400
    except HTTPException:
        raise  # e.g. 413 Request Entity Too Large: handled by the error handlers below
    except Exception:
        app.logger.exception('Matrix inversion failed')
        return error_response('Calculation error', 'An unexpected error prevented the inversion.',
                              'Check Matrix A and try again.', 500)


@app.errorhandler(413)
def too_large(_error):
    return error_response('Request too large', 'The submitted data is larger than allowed.',
                          f'Use at most a {MAX_DIMENSION}×{MAX_DIMENSION} matrix with short entries.', 413)


@app.errorhandler(405)
def method_not_allowed(_error):
    return error_response('Method not allowed', 'This address only accepts POST requests.',
                          'Use the Find inverse button in the app.', 405)


if __name__ == '__main__':
    app.run(debug=False)
