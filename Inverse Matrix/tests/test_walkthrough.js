// Rendering tests for static/walkthrough.js, using records produced by the
// real engine (tests/fixtures/walkthrough.json, kept current by test_walkthrough.py).
// Run with: node --test tests/test_walkthrough.js
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const wt = require(path.join(__dirname, '..', 'static', 'walkthrough.js'));
const fixture = require(path.join(__dirname, 'fixtures', 'walkthrough.json'));

function strip(html) { return html.replace(/<[^>]+>/g, '').replace(/\s+/g, ' '); }

test('every section and operation renders without gaps', () => {
    for (const [name, w] of Object.entries(fixture)) {
        for (const section of wt.sections) {
            const text = strip(section.render(w));
            assert.ok(text.length > 20, name + ': ' + section.id);
            assert.doesNotMatch(text, /undefined|NaN|\bnull\b|\[object/, name + ': ' + section.id);
        }
        w.operations.forEach((_, i) => {
            const text = strip(wt.renderOperation(w, i));
            assert.doesNotMatch(text, /undefined|NaN|\bnull\b|\[object/, name + ' op ' + (i + 1));
            for (const letter of ['A', 'B', 'C', 'D', 'E', 'F']) assert.match(wt.renderOperation(w, i), new RegExp('wt-letter">' + letter + '<'));
        });
    }
});

test('the running example explains each entry with its arithmetic', () => {
    const text = strip(wt.renderOperation(fixture.running, 1));
    assert.match(text, /R2 → R2 − 5R1/);
    assert.match(text, /The original entry in row 2, column 1 is 5\./);
    assert.match(text, /Therefore 5 − 5 = 0\./);
    assert.match(text, /= 6\/2 − 5\/2/);          // common denominator line
    assert.match(text, /Therefore 1 − 0 = 1\..*Subtracting 0 changes nothing/);
    assert.match(text, /Row 1 is not part of this operation/);
});

test('entry history lists every version', () => {
    const text = strip(wt.historyHTML(fixture.running, 2, 1));
    assert.match(text, /a2,1\(0\) = 5/);
    assert.match(text, /a2,1\(2\) = 5 − 5 × 1 = 0/);
    const swap = strip(wt.historyHTML(fixture.swap, 1, 1));
    assert.match(swap, /moved here from row 2/);
});

test('singular matrices explain where elimination stops', () => {
    const ops = wt.sections.find(s => s.id === 'operations').render(fixture.singular);
    assert.match(strip(ops), /No pivot\. That entry is 0\./);
    const final = wt.sections.find(s => s.id === 'final').render(fixture.singular);
    assert.match(strip(final), /A has no inverse/);
});
