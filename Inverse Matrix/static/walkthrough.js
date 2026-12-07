/* Inverse Calculator – detailed walkthrough ("Full solution").
 *
 * Renders the `walkthrough` record that /calculate returns (built by
 * walkthrough.py from the solver's own steps). Nothing is computed here:
 * every number and every line of arithmetic comes from the server record,
 * and this file only turns it into readable sentences and tables.
 *
 * Heavy parts (each row operation, the matrix timeline, the verification)
 * are rendered the first time they are opened, so a 10 × 10 matrix does
 * not build thousands of nodes up front.
 */
'use strict';

(function (root) {
    /* ---------- Small formatting helpers (pure) ---------- */

    function esc(value) {
        return String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;')
            .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }
    /* A number or expression from the server, with typographic minus signs. */
    function num(s) { return esc(String(s).replace(/-/g, '−')); }
    /* A number used as a factor: negatives and fractions in parentheses. */
    function fac(s) { s = String(s); return /[-\/]/.test(s) ? '(' + num(s) + ')' : num(s); }
    /* A number after + or −: negatives in parentheses. */
    function opnd(s) { s = String(s); return /^-/.test(s) ? '(' + num(s) + ')' : num(s); }
    function plural(n, word) { return n + ' ' + word + (n === 1 ? '' : 's'); }
    function list(items) {
        if (items.length <= 1) return items.join('');
        return items.slice(0, -1).join(', ') + ' and ' + items[items.length - 1];
    }
    /* a_{r,c}, optionally primed (new value) or with a version superscript. */
    function sym(r, c, prime, version) {
        return '<span class="wt-sym"><var>a</var>' + (prime ? '′' : '') + '<sub>' + r + ',' + c + '</sub>' +
            (version !== undefined && version !== null ? '<sup>(' + version + ')</sup>' : '') + '</span>';
    }
    function rowName(r) { return 'R<sub>' + r + '</sub>'; }
    function colPhrase(c, n) {
        return c <= n ? 'column ' + c + ' (left side, part of <var>A</var>)'
            : 'column ' + c + ' (right side, column ' + (c - n) + ' of the identity part)';
    }
    var AINV = '<var>A</var><sup>−1</sup>';

    /* Operation in notation, as the prompt writes it: R2 → R2 − 2R1. */
    function opNotation(op) {
        var t = rowName(op.target);
        if (op.type === 'swap') return t + ' ↔ ' + rowName(op.source);
        if (op.type === 'scale') return t + ' → ' + fac(op.k) + ' ' + t;
        var k = op.k === '1' ? '' : fac(op.k);
        return t + ' → ' + t + ' ' + (op.sign === '-' ? '−' : '+') + ' ' + k + rowName(op.source);
    }

    /* Why one entry changed (or did not) – built only from the record's numbers. */
    function entryReason(op, e, n) {
        var c = e.col, isPivotCol = c === op.column;
        if (op.type === 'scale') {
            if (isPivotCol) return 'This is the pivot. Multiplying it by ' + num(op.k) + ' turns it into 1, which is the whole point of this step.';
            if (e.old === '0') return 'Zero times any number is zero, so this entry stays 0.';
            if (c > n) return 'This entry is on the right side. It is multiplied too, because a row operation acts on the whole row of [<var>A</var> | <var>I</var>]; the right side keeps a record of every operation and ends up as ' + AINV + '.';
            return 'This entry is not the pivot, but a row is always scaled as a whole: every entry is multiplied by the same number so the row keeps its meaning.';
        }
        if (isPivotCol) return 'This is the entry being eliminated. It had to become 0 so that column ' + c + ' matches the identity matrix.';
        if (e.src === '0') return 'Row ' + op.source + ' has 0 in this column, and ' + num(op.k) + ' × 0 = 0. ' + (op.sign === '-' ? 'Subtracting' : 'Adding') + ' 0 changes nothing, so the entry keeps its value ' + num(e.old) + '.';
        if (c > n) return 'This entry is on the right side. It changes too, because the same operation must be applied to the whole row of [<var>A</var> | <var>I</var>]; the right side keeps a record of every operation and ends up as ' + AINV + '.';
        return 'This entry is not the one being eliminated, but a row operation must treat every entry of the row the same way, otherwise it would not be a valid row operation.';
    }

    function entrySentence(op, e) {
        var where = 'The original entry in row ' + op.target + ', column ' + e.col + ' is <b>' + num(e.old) + '</b>. ';
        if (op.type === 'scale') {
            return where + 'We multiply it by ' + num(op.k) + ': ' + fac(op.k) + ' × ' + fac(e.old) + ' = <b>' + num(e.new) + '</b>.';
        }
        var verb = op.sign === '-' ? 'subtract' : 'add';
        var times = op.k === '1' ? 'the entry' : num(op.k) + ' times the entry';
        return where + 'We ' + verb + ' ' + times + ' of row ' + op.source + ' in the same column, which is ' + num(e.src) +
            (op.k === '1' ? '' : ' (' + fac(op.k) + ' × ' + fac(e.src) + ' = ' + num(e.product) + ')') +
            '. Therefore ' + num(e.old) + ' ' + (op.sign === '-' ? '−' : '+') + ' ' + opnd(e.product) + ' = <b>' + num(e.new) + '</b>.';
    }

    /* ---------- Matrix rendering ---------- */

    /* An augmented matrix [L | R]. Every cell can be clicked to see its history. */
    function augMatrix(state, n, opts) {
        opts = opts || {};
        var labels = '<div class="wt-rlabels" aria-hidden="true">' + state.map(function (_, r) {
            return '<span>' + rowName(r + 1) + '</span>';
        }).join('') + '</div>';
        var html = '<div class="wt-aug-wrap">' + labels + '<div class="matrix-bracket wt-aug"><table class="matrix-table">';
        state.forEach(function (row, r) {
            var rcls = opts.target === r + 1 ? ' class="is-target"' : opts.source === r + 1 ? ' class="is-source"' : '';
            html += '<tr' + rcls + '>';
            row.forEach(function (v, c) {
                var key = (r + 1) + ',' + (c + 1), cls = [];
                if (c === n && row.length > n) cls.push('split');
                if (opts.changed && opts.changed[key]) cls.push('is-changed');
                if (opts.pivotCol === c + 1) cls.push('is-pcol');
                if (opts.pivot === key) cls.push('is-pivot');
                if ((opts.markLeft && c < n) || (opts.markRight && c >= n)) cls.push('is-mark');
                html += '<td class="wt-cell ' + cls.join(' ') + '" data-r="' + (r + 1) + '" data-c="' + (c + 1) +
                    '" tabindex="0" role="button" aria-label="Row ' + (r + 1) + ', column ' + (c + 1) + ': ' + num(v) +
                    '. Show its history.">' + num(v) + '</td>';
            });
            html += '</tr>';
        });
        return html + '</table></div></div>';
    }

    function plainMatrix(rows, cls) {
        return '<div class="matrix-bracket ' + (cls || '') + '"><table class="matrix-table">' + rows.map(function (row) {
            return '<tr>' + row.map(function (v) { return '<td>' + num(v) + '</td>'; }).join('') + '</tr>';
        }).join('') + '</table></div>';
    }

    function identityRows(n) {
        return Array.from({ length: n }, function (_, i) {
            return Array.from({ length: n }, function (_, j) { return i === j ? '1' : '0'; });
        });
    }

    function labeled(label, body) {
        return '<div class="labeled-matrix"><span class="matrix-label">' + label + ' =</span>' + body + '</div>';
    }

    /* The three-badge trail: Original → Operation → Updated. */
    function trail(old, expr, value) {
        return '<div class="wt-trail"><span class="wt-badge b-orig">Original</span><span class="wt-val">' + num(old) + '</span>' +
            '<span class="wt-arrow" aria-hidden="true">→</span><span class="wt-badge b-op">Operation</span><span class="wt-val">' + num(expr) + '</span>' +
            '<span class="wt-arrow" aria-hidden="true">→</span><span class="wt-badge b-new">Updated</span><span class="wt-val">' + num(value) + '</span></div>';
    }

    /* A vertical derivation: first line, then "= …" lines, last one boxed. */
    function derivation(first, lines, note) {
        var html = '<ol class="wt-calc"><li>' + first + '</li>';
        lines.forEach(function (line, i) {
            var last = i === lines.length - 1;
            html += '<li><span class="wt-eq">=</span> ' + (last ? '<span class="wt-box">' + num(line) + '</span>' : num(line)) + '</li>';
            if (i === 0 && note) html += '<li class="wt-side">' + note + '</li>';
        });
        return html + '</ol>';
    }

    /* ---------- Pieces of the walkthrough ---------- */

    function part(letter, title, body) {
        return '<section class="wt-part"><h5><span class="wt-letter">' + letter + '</span>' + title + '</h5>' + body + '</section>';
    }

    function pivotBlock(w, p) {
        var n = w.size, c = p.column;
        var html = '<div class="wt-pivot"><p class="wt-pivot-title">Pivot for column ' + c + '</p><ul>';
        html += '<li><b>Goal.</b> Column ' + c + ' must become column ' + c + ' of the identity matrix: a 1 at position (' + c + ', ' + c + ') and 0 in every other row.</li>';
        html += '<li><b>Pivot position.</b> Row ' + c + ', column ' + c + ' (the diagonal). ' +
            (c > 1 ? 'Rows above it already hold finished pivots, so only ' : 'Any row could supply it, so ') +
            (c < n ? 'rows ' + c + ' to ' + n + ' are' : 'row ' + c + ' is') + ' searched. ' +
            (c < n ? 'Their entries' : 'Its entry') + ' in column ' + c + ': ' +
            p.candidates.map(function (x) { return 'row ' + x.row + ' → ' + num(x.value); }).join(', ') + '.</li>';
        if (p.row === null) {
            html += '<li class="wt-bad"><b>No pivot.</b> ' + (p.candidates.length > 1 ? 'Every one of these entries is 0.' : 'That entry is 0.') + ' No row exchange can bring a nonzero number to the diagonal, ' +
                'and 0 cannot be turned into 1 by multiplying. So column ' + c + ' can never match the identity matrix: <var>A</var> is singular and has no inverse. The elimination stops here.</li>';
            return html + '</ul></div>';
        }
        html += '<li><b>Pivot chosen.</b> Row ' + p.row + ', value <b>' + num(p.value) + '</b>. It is the first nonzero entry on or below the diagonal. ' +
            'Because every calculation here is exact (fractions, no rounding), any nonzero value works; taking the first one moves as few rows as possible.</li>';
        html += p.swap
            ? '<li><b>Row exchange: needed.</b> Position (' + c + ', ' + c + ') holds ' + num(p.candidates[0].value) + ', so row ' + c + ' and row ' + p.row + ' are swapped to bring ' + num(p.value) + ' onto the diagonal.</li>'
            : '<li><b>Row exchange: not needed.</b> The diagonal entry is already nonzero.</li>';
        html += p.scale
            ? '<li><b>Make the pivot 1.</b> The pivot is ' + num(p.value) + ', not 1, so row ' + c + ' is multiplied by 1/' + fac(p.value) + '. A pivot of 1 is what the identity matrix needs, and it makes clearing the rest of the column simple: to remove a value <var>v</var>, subtract <var>v</var> × the pivot row.</li>'
            : '<li><b>Make the pivot 1.</b> The pivot is already 1, so no scaling is needed.</li>';
        var nonzero = p.others.filter(function (x) { return x.value !== '0'; });
        var zero = p.others.filter(function (x) { return x.value === '0'; });
        if (p.others.length) {
            html += '<li><b>Clear the column.</b> ' + (nonzero.length
                ? (nonzero.length > 1 ? 'Rows ' : 'Row ') + list(nonzero.map(function (x) { return x.row + ' (value ' + num(x.value) + ')'; })) +
                  (nonzero.length > 1 ? ' need an operation to make their' : ' needs an operation to make its') + ' column-' + c + ' entry 0.'
                : 'No other row needs work.') +
                (zero.length ? ' Row' + (zero.length > 1 ? 's ' : ' ') + list(zero.map(function (x) { return String(x.row); })) + ' already ' + (zero.length > 1 ? 'have' : 'has') + ' 0 there, so ' + (zero.length > 1 ? 'they are' : 'it is') + ' left alone.' : '') + '</li>';
        }
        return html + '</ul></div>';
    }

    function swapTable(op, n) {
        var cols = op.rows.target.length, head = '<tr><th></th>';
        for (var c = 1; c <= cols; c++) head += '<th class="' + (c === n + 1 ? 'split' : '') + '">' + c + '</th>';
        head += '</tr>';
        function line(label, values) {
            return '<tr><th scope="row">' + label + '</th>' + values.map(function (v, i) {
                return '<td class="' + (i === n ? 'split' : '') + '">' + num(v) + '</td>';
            }).join('') + '</tr>';
        }
        return '<div class="wt-scroll"><table class="wt-swap">' + head +
            line('Row ' + op.target + ' before', op.rows.target) + line('Row ' + op.target + ' after', op.rows.source) +
            line('Row ' + op.source + ' before', op.rows.source) + line('Row ' + op.source + ' after', op.rows.target) +
            '</table></div>';
    }

    function renderOperation(w, i) {
        var op = w.operations[i], n = w.size, before = w.states[op.before], after = w.states[op.after];
        var html = '';
        // A. Operation identification
        var idText;
        if (op.type === 'swap') {
            idText = 'Row ' + op.target + ' and row ' + op.source + ' exchange places. No arithmetic is done: every number keeps its value and moves to the other row.';
        } else if (op.type === 'scale') {
            idText = 'Row ' + op.target + ' is modified: each of its ' + 2 * n + ' entries is multiplied by ' + num(op.k) + '. No other row is used.';
        } else {
            idText = 'Row ' + op.target + ' is modified (the target row). Row ' + op.source + ' is used (the source row): ' +
                (op.k === '1' ? 'its entries are ' : 'its entries are multiplied by ' + num(op.k) + ' and ') +
                (op.sign === '-' ? 'subtracted from' : 'added to') + ' the entries of row ' + op.target + '. Row ' + op.source + ' itself does not change.';
        }
        html += part('A', 'Operation', '<p class="wt-formula">' + opNotation(op) + '</p><p>' + idText + '</p>' +
            '<p class="wt-purpose"><b>Why this operation:</b> ' + esc(op.purpose) + '</p>');

        // B. Matrix before
        var pivotKey = op.column + ',' + op.column;
        html += part('B', 'Augmented matrix before the operation',
            augMatrix(before, n, { target: op.target, source: op.source, pivotCol: op.column, pivot: op.type === 'swap' ? null : pivotKey }) +
            '<p class="wt-legend"><span class="lg lg-target"></span>row being changed' +
            (op.type === 'add' ? '<span class="lg lg-source"></span>row being used' : op.type === 'swap' ? '<span class="lg lg-source"></span>other row of the swap' : '') +
            '<span class="lg lg-pcol"></span>pivot column ' + op.column + '</p>');

        // C. Effect on each entry
        var c;
        if (op.type === 'swap') {
            var moves = '';
            for (c = 0; c < 2 * n; c++) {
                moves += '<li>' + sym(op.target, c + 1) + ': ' + num(op.rows.target[c]) + ' → <b>' + num(op.rows.source[c]) + '</b> (came from row ' + op.source + ')' +
                    '; ' + sym(op.source, c + 1) + ': ' + num(op.rows.source[c]) + ' → <b>' + num(op.rows.target[c]) + '</b> (came from row ' + op.target + ')</li>';
            }
            html += part('C', 'Effect on each entry',
                '<p>Row ' + op.target + ' was [' + op.rows.target.map(num).join(', ') + ']. Row ' + op.source + ' was [' + op.rows.source.map(num).join(', ') + ']. ' +
                'After the swap each row holds the other row\'s numbers, in the same columns.</p>' + swapTable(op, n) +
                '<details class="wt-more"><summary>Every entry, one by one (' + 4 * n + ' moves)</summary><ul class="wt-moves">' + moves + '</ul></details>');
        } else {
            var general = op.type === 'scale'
                ? sym(op.target, '<var>c</var>', true) + ' = ' + fac(op.k) + ' · ' + sym(op.target, '<var>c</var>')
                : sym(op.target, '<var>c</var>', true) + ' = ' + sym(op.target, '<var>c</var>') + ' ' + (op.sign === '-' ? '−' : '+') + ' ' +
                  (op.k === '1' ? '' : fac(op.k) + ' · ') + sym(op.source, '<var>c</var>');
            var cards = op.entries.map(function (e) {
                var c1 = e.col;
                var symbolic = op.type === 'scale'
                    ? sym(op.target, c1, true) + ' = ' + fac(op.k) + ' · ' + sym(op.target, c1)
                    : sym(op.target, c1, true) + ' = ' + sym(op.target, c1) + ' ' + (op.sign === '-' ? '−' : '+') + ' ' + (op.k === '1' ? '' : fac(op.k) + ' · ') + sym(op.source, c1);
                var lines = [e.substitution].concat(e.work);
                var note = e.product_work ? 'First the multiplication: ' + num(e.product_work) : '';
                return '<article class="wt-entry' + (e.changed ? '' : ' is-same') + (c1 === op.column ? ' is-key' : '') + '">' +
                    '<header class="wt-entry-head"><span>' + sym(op.target, c1) + '</span><span class="wt-entry-where">row ' + op.target + ', ' + colPhrase(c1, n) + '</span>' +
                    '<span class="wt-tag">' + (e.changed ? 'changed' : 'unchanged') + '</span></header>' +
                    trail(e.old, e.substitution, e.new) +
                    derivation(symbolic, lines, note) +
                    '<p class="wt-why">' + entrySentence(op, e) + ' ' + entryReason(op, e, n) + '</p></article>';
            }).join('');
            html += part('C', 'Effect on each entry',
                '<p>General formula for every column <var>c</var> = 1, …, ' + 2 * n + ':</p><p class="wt-formula">' + general + '</p>' +
                '<p>Each of the ' + 2 * n + ' entries of row ' + op.target + ' is worked out below: original value, substitution, arithmetic and result.</p>' +
                '<div class="wt-entries">' + cards + '</div>');
        }

        // D. Unchanged rows
        var unchanged = op.unchanged_rows.map(function (r) {
            return '<li>' + rowName(r) + ' = [' + before[r - 1].map(num).join(', ') + ']</li>';
        }).join('');
        html += part('D', 'Rows that do not change', op.unchanged_rows.length
            ? '<p>' + (op.unchanged_rows.length === 1 ? 'Row ' : 'Rows ') + list(op.unchanged_rows.map(String)) +
              (op.unchanged_rows.length === 1 ? ' is' : ' are') + ' not part of this operation. An elementary row operation changes only its target row' +
              (op.type === 'swap' ? 's' : '') + (op.type === 'add' ? ' (row ' + op.source + ' is only read)' : '') + ', so every entry here keeps its value:</p><ul class="wt-rows">' + unchanged + '</ul>'
            : '<p>Every row takes part in this operation.</p>');

        // E. Matrix after
        var changed = {};
        if (op.type === 'swap') {
            for (c = 1; c <= 2 * n; c++) {
                if (before[op.target - 1][c - 1] !== after[op.target - 1][c - 1]) changed[op.target + ',' + c] = true;
                if (before[op.source - 1][c - 1] !== after[op.source - 1][c - 1]) changed[op.source + ',' + c] = true;
            }
        } else {
            op.entries.forEach(function (e) { if (e.changed) changed[op.target + ',' + e.col] = true; });
        }
        html += part('E', 'Augmented matrix after the operation',
            augMatrix(after, n, { target: op.target, source: op.type === 'swap' ? op.source : null, changed: changed }) +
            '<p class="wt-legend"><span class="lg lg-changed"></span>entries whose value changed (' + Object.keys(changed).length + ')</p>');

        // F. Outcome and what comes next
        var next = w.operations[i + 1], nextText;
        if (next && next.column === op.column) nextText = 'Next: ' + esc(next.explanation.charAt(0).toLowerCase() + next.explanation.slice(1));
        else if (next) nextText = 'Next: column ' + next.column + '. Choose its pivot, then repeat the same pattern.';
        else if (w.invertible) nextText = 'The left side is now the identity matrix, so the elimination is finished. The right side is ' + AINV + ' (see <b>8. Final inverse</b>).';
        else nextText = 'Next: column ' + w.failure_column + ', where no pivot can be found (see below).';
        html += part('F', 'Outcome', '<p>' + esc(op.outcome) + '</p><p>' + nextText + '</p>');
        return html;
    }

    function determinantHTML(w) {
        var d = w.determinant, n = w.size;
        var html = '';
        if (d.two_by_two) {
            html += '<p>For a 2 × 2 matrix, det <var>A</var> = ' + sym(1, 1) + sym(2, 2) + ' − ' + sym(1, 2) + sym(2, 1) + ':</p>' +
                derivation('det <var>A</var>', [d.two_by_two.substitution].concat(d.two_by_two.work));
        }
        if (w.invertible) {
            html += '<p>' + (d.two_by_two ? 'The elimination below gives the same value: ' : 'The determinant comes out of the elimination below: ') +
                'each pivot we divide by contributes a factor, and each row swap flips the sign. Here there ' + (d.swaps === 1 ? 'is 1 swap' : 'are ' + d.swaps + ' swaps') +
                ' and the pivots are ' + d.pivots.map(num).join(', ') + ', so</p><p class="wt-formula">det <var>A</var> = ' +
                (d.swaps ? '(−1)<sup>' + d.swaps + '</sup> × ' : '') + d.pivots.map(fac).join(' × ') + ' = <span class="wt-box">' + num(d.value) + '</span></p>' +
                '<p>Because det <var>A</var> ≠ 0, <var>A</var> <b>is invertible</b>, and its inverse is unique.</p>';
        } else {
            html += '<p>' + (d.two_by_two ? '' : 'The elimination below finds a column with no pivot (column ' + w.failure_column + '). ') +
                'det <var>A</var> = 0, so <var>A</var> <b>is not invertible</b> (singular). We still carry out the elimination to show exactly where it fails.</p>';
        }
        return html;
    }

    function sectionInterpretation(w) {
        var n = w.size;
        return '<p><var>A</var> is a <b>' + n + ' × ' + n + '</b> matrix: ' + plural(n, 'row') + ' and ' + plural(n, 'column') + ', ' + n * n + ' entries in all. ' +
            'Only square matrices can have an inverse.</p>' +
            '<p><b>What an inverse is.</b> The inverse ' + AINV + ' is the matrix that undoes <var>A</var>, the way 1/5 undoes multiplying by 5. It is defined by</p>' +
            '<p class="wt-formula"><var>A</var>' + AINV + ' = <var>I</var> &nbsp;and&nbsp; ' + AINV + '<var>A</var> = <var>I</var></p>' +
            '<p><b>Why the identity matrix.</b> <var>I</var> has 1s on the diagonal and 0s everywhere else. It plays the role of the number 1: <var>I M</var> = <var>M</var> for every matrix <var>M</var>. ' +
            'So asking for a matrix with <var>A</var> × (it) = <var>I</var> is the matrix version of 5 × 1/5 = 1.</p>' +
            '<div class="work">' + labeled('<var>I</var><sub>' + n + '</sub>', plainMatrix(identityRows(n))) + '</div>' +
            '<p><b>Is <var>A</var> invertible?</b> A square matrix has an inverse exactly when its determinant is not 0.</p>' + determinantHTML(w) +
            '<p><b>The plan (Gauss-Jordan elimination).</b> Write <var>A</var> and <var>I</var> side by side as [<var>A</var> | <var>I</var>] and use row operations to turn the left side into <var>I</var>. ' +
            'Each row operation is the same as multiplying on the left by an elementary matrix <var>E</var>. If <var>E<sub>k</sub></var> ··· <var>E</var><sub>1</sub><var>A</var> = <var>I</var>, ' +
            'then <var>E<sub>k</sub></var> ··· <var>E</var><sub>1</sub> = ' + AINV + ', and the right side, which started as <var>I</var>, has been multiplied by exactly that product.</p>';
    }

    function sectionOriginal(w) {
        var n = w.size, rows = w.matrix.map(function (row, r) {
            return '<li>' + rowName(r + 1) + ' = [' + row.map(num).join(', ') + ']</li>';
        }).join('');
        return '<div class="work">' + labeled('<var>A</var>', plainMatrix(w.matrix, 'wt-strong')) + '</div>' +
            '<p>Entry ' + sym('<var>i</var>', '<var>j</var>') + ' is the number in row <var>i</var>, column <var>j</var>. For example ' + sym(1, 1) + ' = ' + num(w.matrix[0][0]) +
            (n > 1 ? ' and ' + sym(n, 1) + ' = ' + num(w.matrix[n - 1][0]) : '') + '. Its rows are:</p><ul class="wt-rows">' + rows + '</ul>';
    }

    function sectionAugmented(w) {
        var n = w.size;
        return '<p>Place <var>A</var> on the left and the identity matrix <var>I</var> on the right, separated by a bar:</p>' +
            '<div class="work">' + labeled('<var>A</var>', plainMatrix(w.matrix)) + '<span class="equals">and</span>' + labeled('<var>I</var>', plainMatrix(identityRows(n))) +
            '<span class="equals">→</span>' + labeled('[<var>A</var> | <var>I</var>]', augMatrix(w.states[0], n, { markRight: true })) + '</div>' +
            '<ul class="wt-plain-list"><li><b>Left side, columns 1–' + n + ':</b> the matrix <var>A</var>. Row operations will turn it into <var>I</var>.</li>' +
            '<li><b>Right side, columns ' + (n + 1) + '–' + 2 * n + ':</b> the identity matrix. It receives every operation done to the left side, so it records their combined effect.</li>' +
            '<li><b>The bar</b> only marks where <var>A</var> ends; each row of [<var>A</var> | <var>I</var>] is always treated as one unit of ' + 2 * n + ' numbers.</li>' +
            '<li><b>Why it works:</b> at the end the left side is <var>I</var> and the right side is ' + AINV + ', i.e. [<var>A</var> | <var>I</var>] becomes [<var>I</var> | ' + AINV + '].</li></ul>' +
            '<p class="wt-hint">Tip: click any number in an augmented matrix on this page to see every value it has had.</p>';
    }

    function sectionPivots(w) {
        var rows = w.pivots.map(function (p) {
            if (p.row === null) return '<tr class="wt-bad"><td>' + p.column + '</td><td colspan="4">no nonzero entry on or below the diagonal: no pivot, elimination stops</td></tr>';
            var cleared = p.others.filter(function (x) { return x.value !== '0'; }).map(function (x) { return x.row; });
            return '<tr><td>' + p.column + '</td><td>row ' + p.row + ', value ' + num(p.value) + '</td><td>' + (p.swap ? 'swap rows ' + p.column + ' and ' + p.row : 'none') +
                '</td><td>' + (p.scale ? 'multiply by 1/' + fac(p.value) : 'already 1') + '</td><td>' + (cleared.length ? 'rows ' + cleared.join(', ') : '—') + '</td></tr>';
        }).join('');
        return '<p>Gauss-Jordan elimination works one column at a time, from left to right. In each column it picks a <b>pivot</b>: a nonzero number that will sit on the diagonal. ' +
            'The pivot is turned into 1, and then used to turn every other entry of its column into 0. ' +
            'The full reasoning for each pivot appears in <b>5. Row operations</b>, right before the operations it causes.</p>' +
            '<div class="wt-scroll"><table class="wt-table"><thead><tr><th>Column</th><th>Pivot</th><th>Row exchange</th><th>Make it 1</th><th>Rows cleared</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
    }

    function sectionOperations(w) {
        if (!w.operations.length && w.invertible) {
            return '<p><var>A</var> is already the identity matrix, so no row operation is needed: [<var>A</var> | <var>I</var>] is already [<var>I</var> | <var>I</var>], and ' + AINV + ' = <var>I</var>.</p>' +
                w.pivots.map(function (p) { return pivotBlock(w, p); }).join('');
        }
        var html = '<p>Each operation below follows the same structure: <b>A</b> the operation, <b>B</b> the matrix before, <b>C</b> every entry worked out, ' +
            '<b>D</b> the rows that stay the same, <b>E</b> the matrix after, <b>F</b> what was achieved. Open one to follow it.</p>';
        w.pivots.forEach(function (p) {
            html += '<div class="wt-col-group"><h4 class="wt-col-title">Column ' + p.column + '</h4>' + pivotBlock(w, p);
            if (p.row !== null) {
                if (p.last_step < p.first_step) html += '<p class="wt-hint">Column ' + p.column + ' is already correct, so it needs no operation.</p>';
                html += '<ol class="wt-ops">';
                for (var s = p.first_step; s <= p.last_step; s++) {
                    var op = w.operations[s - 1];
                    html += '<li><details class="wt-op" data-lazy="op" data-index="' + (s - 1) + '"><summary class="wt-op-head">' +
                        '<span class="op-num">Operation ' + op.index + '</span><span class="wt-op-text"><span class="wt-op-formula">' + opNotation(op) + '</span>' +
                        '<span class="wt-op-plain">' + esc(op.explanation) + '</span></span></summary><div class="wt-op-body"></div></details></li>';
                }
                html += '</ol>';
            }
            html += '</div>';
        });
        return html;
    }

    function sectionHistory(w) {
        var n = w.size, last = w.states[w.states.length - 1];
        var sample = { r: n, c: 1 };
        // Prefer an entry that actually changed, to make the example useful.
        outer: for (var r = n; r >= 1; r--) {
            for (var c = 1; c <= 2 * n; c++) {
                if (w.history[r - 1][c - 1].some(function (h) { return h.op && h.changed; })) { sample = { r: r, c: c }; break outer; }
            }
        }
        return '<p>Every entry of [<var>A</var> | <var>I</var>] keeps its full history: the starting value ' + sym('<var>i</var>', '<var>j</var>', false, 0) +
            ' and the value after each operation that touched it, ' + sym('<var>i</var>', '<var>j</var>', false, '<var>k</var>') + ' after operation <var>k</var>. ' +
            'Nothing is overwritten. Click any number below (or in any augmented matrix on this page) to inspect it.</p>' +
            '<div class="work">' + labeled('Final matrix', augMatrix(last, n, {})) + '</div>' +
            '<p class="wt-hint">Example: the history of position (' + sample.r + ', ' + sample.c + ').</p>' + historyHTML(w, sample.r, sample.c);
    }

    function historyHTML(w, r, c) {
        var n = w.size, h = w.history[r - 1][c - 1];
        var html = '<div class="wt-history"><p class="wt-history-title">Position (' + r + ', ' + c + '): row ' + r + ', ' + colPhrase(c, n) + '</p><ol>';
        h.forEach(function (entry) {
            if (!entry.op) {
                html += '<li><span class="wt-badge b-orig">Original</span> ' + sym(r, c, false, 0) + ' = <b>' + num(entry.value) + '</b> <span class="wt-dim">starting value in [<var>A</var> | <var>I</var>]' +
                    (c > n ? ' (identity part: ' + (r === c - n ? '1 on its diagonal' : '0 off its diagonal') + ')' : '') + '</span></li>';
                return;
            }
            var op = w.operations[entry.op - 1];
            var label = '<span class="wt-badge b-op">Operation ' + entry.op + '</span> <span class="wt-dim">' + opNotation(op) + ':</span> ';
            if (entry.moved_from) {
                html += '<li>' + label + sym(r, c, false, entry.op) + ' = <b>' + num(entry.value) + '</b> <span class="wt-dim">moved here from row ' + entry.moved_from + ' by the swap' +
                    (entry.changed ? '' : ' (same value as before)') + '</span></li>';
            } else {
                html += '<li>' + label + sym(r, c, false, entry.op) + ' = ' + num(entry.expr) + ' = <b>' + num(entry.value) + '</b>' +
                    (entry.changed ? '' : ' <span class="wt-dim">(unchanged)</span>') + '</li>';
            }
        });
        var first = h[0].value, final = h[h.length - 1].value;
        html += '</ol><p class="wt-dim">' + (h.length === 1 ? 'No operation touched this entry, so it still holds its starting value ' + num(first) + '.'
            : 'Touched by ' + plural(h.length - 1, 'operation') + '; it went from ' + num(first) + ' to ' + num(final) + '.') + '</p></div>';
        return html;
    }

    function sectionTimeline(w) {
        var n = w.size;
        var html = '<ol class="wt-timeline"><li><p class="wt-tl-label">Start: [<var>A</var> | <var>I</var>]</p>' + augMatrix(w.states[0], n, {}) + '</li>';
        w.operations.forEach(function (op) {
            html += '<li><p class="wt-tl-label">After operation ' + op.index + ': ' + opNotation(op) + '</p>' +
                augMatrix(w.states[op.after], n, { target: op.target, source: op.type === 'swap' ? op.source : null }) + '</li>';
        });
        return html + '</ol>';
    }

    function sectionFinal(w) {
        var n = w.size;
        if (!w.invertible) {
            return '<p>The elimination stopped at column ' + w.failure_column + ' because that column has no nonzero entry on or below the diagonal. ' +
                'The left side can never become <var>I</var>, so there is no [<var>I</var> | ' + AINV + '] to read: <b><var>A</var> has no inverse.</b></p>' +
                '<div class="work">' + labeled('Where it stopped', augMatrix(w.states[w.states.length - 1], n, { pivotCol: w.failure_column })) + '</div>';
        }
        var last = w.states[w.states.length - 1];
        var cells = '';
        for (var i = 1; i <= n; i++) {
            for (var j = 1; j <= n; j++) {
                cells += '<li>(' + AINV + ')<sub>' + i + ',' + j + '</sub> = <b>' + num(w.inverse[i - 1][j - 1]) + '</b> <span class="wt-dim">read from position (' + i + ', ' + (n + j) +
                    '), which started as ' + (i === j ? '1' : '0') + ' in <var>I</var></span> <button type="button" class="wt-link" data-r="' + i + '" data-c="' + (n + j) + '">history</button></li>';
            }
        }
        return '<p>After the last operation the augmented matrix has the form [<var>I</var> | ' + AINV + ']:</p>' +
            '<div class="work">' + augMatrix(last, n, { markRight: true }) + '</div>' +
            '<ul class="wt-plain-list"><li><b>Why the left side is <var>I</var>.</b> Every column got a pivot of 1 and every other entry in it was made 0, column by column. That is exactly the identity matrix.</li>' +
            '<li><b>Why the right side is ' + AINV + '.</b> All operations together equal one matrix <var>E</var> = <var>E<sub>k</sub></var> ··· <var>E</var><sub>1</sub>. On the left, <var>E A</var> = <var>I</var>, so <var>E</var> = ' + AINV + '. ' +
            'The right side started as <var>I</var> and became <var>E I</var> = <var>E</var> = ' + AINV + '.</li>' +
            '<li><b>How to extract it.</b> Drop the left ' + n + ' columns and keep columns ' + (n + 1) + '–' + 2 * n + '.</li>' +
            '<li><b>What each column means.</b> Column <var>j</var> of ' + AINV + ' started as column <var>j</var> of <var>I</var>; it is the solution <var>x</var> of <var>A x</var> = <var>e<sub>j</sub></var>, the vector with 1 in row <var>j</var> and 0 elsewhere.</li></ul>' +
            '<div class="work wt-final-answer">' + labeled(AINV, plainMatrix(w.inverse, 'mx-accent wt-big')) + '</div>' +
            '<details class="wt-more"><summary>Where each entry of ' + AINV + ' comes from (' + n * n + ' entries)</summary><ul class="wt-plain-list wt-map">' + cells + '</ul></details>';
    }

    function verificationRow(w, i) {
        var n = w.size, html = '';
        w.verification.filter(function (v) { return v.row === i; }).forEach(function (v) {
            var j = v.col, terms = [];
            for (var k = 1; k <= n; k++) terms.push('<var>a</var><sub>' + i + ',' + k + '</sub><var>b</var><sub>' + k + ',' + j + '</sub>');
            var expected = i === j ? '1' : '0';
            var products = v.products.map(function (p) { return '<li>' + num(p) + '</li>'; }).join('');
            html += '<article class="wt-entry"><header class="wt-entry-head"><span><var>c</var><sub>' + i + ',' + j + '</sub></span>' +
                '<span class="wt-entry-where">row ' + i + ' of <var>A</var> times column ' + j + ' of ' + AINV + '</span><span class="wt-tag ok">' + (v.value === expected ? '= ' + expected + ' ✓' : '✕') + '</span></header>' +
                derivation('<var>c</var><sub>' + i + ',' + j + '</sub> = ' + terms.join(' + '), [v.substitution].concat(v.work),
                    n > 1 || /\//.test(v.substitution) ? 'Each multiplication:<ul class="wt-products">' + products + '</ul>' : '') +
                '<p class="wt-why">' + (i === j ? 'This is a diagonal entry, so it must equal 1, and it does.' : 'This entry is off the diagonal, so it must equal 0, and it does.') + '</p></article>';
        });
        return '<div class="wt-entries">' + html + '</div>';
    }

    function sectionVerification(w) {
        var n = w.size;
        if (!w.invertible) return '<p>There is no inverse, so there is nothing to multiply. (If some <var>X</var> gave <var>A X</var> = <var>I</var>, then det <var>A</var> × det <var>X</var> = 1, which is impossible when det <var>A</var> = 0.)</p>';
        var groups = '';
        for (var i = 1; i <= n; i++) {
            groups += '<details class="wt-op" data-lazy="verify" data-index="' + i + '"' + '><summary class="wt-op-head"><span class="op-num">Row ' + i + '</span>' +
                '<span class="wt-op-text"><span class="wt-op-plain">Entries ' + Array.from({ length: n }, function (_, j) { return '<var>c</var><sub>' + i + ',' + (j + 1) + '</sub>'; }).join(', ') + '</span></span></summary><div class="wt-op-body"></div></details>';
        }
        return '<p>To confirm the answer, multiply <var>A</var> by <var>B</var> = ' + AINV + ' and check that the product <var>C</var> = <var>AB</var> is <var>I</var>. Each entry of <var>C</var> is a row of <var>A</var> times a column of <var>B</var>:</p>' +
            '<p class="wt-formula"><var>c</var><sub><var>ij</var></sub> = <var>a</var><sub><var>i</var>1</sub><var>b</var><sub>1<var>j</var></sub> + <var>a</var><sub><var>i</var>2</sub><var>b</var><sub>2<var>j</var></sub> + ··· + <var>a</var><sub><var>i</var>' + n + '</sub><var>b</var><sub>' + n + '<var>j</var></sub></p>' +
            '<div class="work">' + labeled('<var>A</var>', plainMatrix(w.matrix)) + labeled('<var>B</var> = ' + AINV, plainMatrix(w.inverse, 'mx-accent')) + '</div>' +
            '<p>All ' + n * n + ' entries are computed below, grouped by row.</p><ol class="wt-ops">' + groups + '</ol>' +
            '<div class="wt-conclude"><div class="work">' + labeled('<var>A</var>' + AINV, plainMatrix(identityRows(n), 'identity-mx')) + '<span class="equals">= <var>I</var></span></div>' +
            '<p>Every diagonal entry came out 1 and every other entry 0, so <var>A</var>' + AINV + ' = <var>I</var>. That is exactly the definition of the inverse, which confirms the answer. ' +
            '(For square matrices, <var>AB</var> = <var>I</var> already forces <var>BA</var> = <var>I</var>; the Verify section above checks both orders anyway.)</p></div>';
    }

    var SECTIONS = [
        { id: 'interpret', title: 'Problem interpretation', render: sectionInterpretation, open: true },
        { id: 'original', title: 'Original matrix', render: sectionOriginal },
        { id: 'augmented', title: 'Augmented matrix [A | I]', render: sectionAugmented },
        { id: 'pivots', title: 'Pivot selection', render: sectionPivots },
        { id: 'operations', title: 'Row operations, entry by entry', render: sectionOperations },
        { id: 'history', title: 'History of every entry', render: sectionHistory },
        { id: 'timeline', title: 'Updated matrices after each operation', render: sectionTimeline },
        { id: 'final', title: 'Final inverse', render: sectionFinal },
        { id: 'verify', title: 'Verification: A × A⁻¹, entry by entry', render: sectionVerification }
    ];

    function sectionMeta(w, id) {
        if (id === 'operations') return w.operations.length ? plural(w.operations.length, 'operation') : 'none needed';
        if (id === 'pivots') return plural(w.pivots.filter(function (p) { return p.row !== null; }).length, 'pivot');
        if (id === 'final') return w.invertible ? '[I | A⁻¹]' : 'no inverse';
        if (id === 'verify') return w.invertible ? w.size * w.size + ' entries' : '—';
        if (id === 'timeline') return w.states.length + (w.states.length === 1 ? ' matrix' : ' matrices');
        return '';
    }

    /* ---------- Browser wiring ---------- */

    var current = null;

    function render(w, container) {
        current = w;
        if (!w) { container.innerHTML = ''; return; }
        container.innerHTML = SECTIONS.map(function (s, i) {
            return '<details class="wt-section" data-lazy="section" data-index="' + i + '"' + (s.open ? ' open' : '') + '>' +
                '<summary class="wt-section-head"><span class="wt-sec-no">' + (i + 1) + '</span><span class="wt-sec-title">' + esc(s.title) + '</span>' +
                '<span class="wt-sec-meta">' + esc(sectionMeta(w, s.id)) + '</span></summary><div class="wt-section-body"></div></details>';
        }).join('');
        container.querySelectorAll('details[open]').forEach(fill);
    }

    /* Render a lazy <details> body the first time it is opened. */
    function fill(details) {
        if (!current || details.getAttribute('data-filled')) return;
        var kind = details.getAttribute('data-lazy'), index = +details.getAttribute('data-index');
        var body = details.querySelector(':scope > div');
        if (!kind || !body) return;
        if (kind === 'section') body.innerHTML = SECTIONS[index].render(current);
        else if (kind === 'op') body.innerHTML = renderOperation(current, index);
        else if (kind === 'verify') body.innerHTML = verificationRow(current, index);
        details.setAttribute('data-filled', '1');
    }

    function dialog() {
        var d = document.getElementById('wt-dialog');
        if (d) return d;
        d = document.createElement('dialog');
        d.id = 'wt-dialog';
        d.className = 'wt-dialog';
        d.setAttribute('aria-labelledby', 'wt-dialog-title');
        d.innerHTML = '<div class="wt-dialog-head"><p id="wt-dialog-title">Entry history</p><button type="button" class="btn-tool" data-close>Close</button></div><div class="wt-dialog-body"></div>';
        d.addEventListener('click', function (e) { if (e.target === d || e.target.closest('[data-close]')) d.close(); });
        document.body.appendChild(d);
        return d;
    }

    function showHistory(r, c) {
        if (!current || !current.history[r - 1] || !current.history[r - 1][c - 1]) return;
        var d = dialog();
        d.querySelector('.wt-dialog-body').innerHTML = historyHTML(current, r, c);
        if (typeof d.showModal === 'function') { if (!d.open) d.showModal(); } else d.setAttribute('open', '');
    }

    function setup(container) {
        // 'toggle' does not bubble, so listen in the capture phase.
        container.addEventListener('toggle', function (e) {
            if (e.target.tagName === 'DETAILS' && e.target.open) fill(e.target);
        }, true);
        container.addEventListener('click', function (e) {
            var cell = e.target.closest('.wt-cell, .wt-link');
            if (cell) showHistory(+cell.getAttribute('data-r'), +cell.getAttribute('data-c'));
        });
        container.addEventListener('keydown', function (e) {
            var cell = e.target.closest && e.target.closest('.wt-cell');
            if (cell && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); showHistory(+cell.getAttribute('data-r'), +cell.getAttribute('data-c')); }
        });
    }

    function setAll(container, open) {
        container.querySelectorAll('details.wt-section').forEach(function (d) { d.open = open; });
        if (open) {
            // Sections render synchronously here so their operations can be opened too.
            container.querySelectorAll('details.wt-section').forEach(fill);
            container.querySelectorAll('details.wt-op').forEach(function (d) { d.open = true; fill(d); });
        }
    }

    var api = {
        render: render, setup: setup, setAll: setAll,
        // Pure helpers, exported for tests.
        opNotation: opNotation, renderOperation: renderOperation, historyHTML: historyHTML,
        sections: SECTIONS
    };
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
    else root.Walkthrough = api;
})(typeof window !== 'undefined' ? window : this);
