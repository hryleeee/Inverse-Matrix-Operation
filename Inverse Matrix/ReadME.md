# Inverse Calculator: Exact Matrix Inverse with Elementary Matrices

A local web application that computes the inverse $A^{-1}$ of a square matrix $A$ (from $1\times1$ to $10\times10$) using **Gauss-Jordan elimination written as a product of elementary matrices**. All arithmetic uses exact rational numbers (`fractions.Fraction`), so the results are never rounded. The application shows every row operation, the arithmetic performed on each entry of the changed row, the elementary matrix $E_i$ of each step, the running product $P_i$, and an exact check that $AA^{-1} = A^{-1}A = I$.

> **How to read this document.** Statements about the application are taken from the source code and name the file and function they come from. Sections marked **Background** explain general linear algebra. Sections marked **Recommendation** describe things the application does *not* do today.

---

## Table of contents

1. [Project overview](#1-project-overview)
2. [Purpose and objectives](#2-purpose-and-objectives)
3. [Key features](#3-key-features)
4. [Feature inventory](#4-feature-inventory)
5. [Technology stack](#5-technology-stack)
6. [System architecture](#6-system-architecture)
7. [Project directory structure](#7-project-directory-structure)
8. [Source code walkthrough](#8-source-code-walkthrough)
9. [How the system works, end to end](#9-how-the-system-works-end-to-end)
10. [Mathematical operations](#10-mathematical-operations)
11. [Detailed matrix inverse computation](#11-detailed-matrix-inverse-computation)
12. [Elementary matrices and row operations](#12-elementary-matrices-and-row-operations)
13. [Computation and solution generation](#13-computation-and-solution-generation)
14. [Data flow and system logic](#14-data-flow-and-system-logic)
15. [Input validation and error handling](#15-input-validation-and-error-handling)
16. [Performance and computational complexity](#16-performance-and-computational-complexity)
17. [System limitations](#17-system-limitations)
18. [Installation and setup](#18-installation-and-setup)
19. [Running the application](#19-running-the-application)
20. [Testing and validation](#20-testing-and-validation)
21. [Security and data management](#21-security-and-data-management)
22. [Known issues](#22-known-issues)
23. [Future improvements (recommendations)](#23-future-improvements-recommendations)
24. [Contributing](#24-contributing)
25. [License](#25-license)
26. [Acknowledgments](#26-acknowledgments)

---

## 1. Project overview

| Item | Value |
|---|---|
| Application name | Inverse Calculator (the page title in `templates/index.html`; older files call it "The Matrix") |
| Type | Local web application: a Python/Flask server and a browser user interface |
| Main operation | Inverse of a square matrix |
| Method | Gauss-Jordan elimination, where every row operation is also built as an explicit elementary matrix $E_i$ |
| Arithmetic | Exact rational arithmetic (`fractions.Fraction`); no floating point in the computation |
| Sizes | $1\times1$ to $10\times10$ (`MAX_DIMENSION = 10` in `app.py`) |
| Entry values | Integers, finite decimals or simple fractions between −1000 and 1000 (`MIN_VALUE`, `MAX_VALUE`) |
| By-products | Determinant, singularity verdict, step-by-step solution, exact verification |

You enter a matrix in the browser. The browser checks the input and sends the entries as strings to `POST /calculate`. The server parses them into exact fractions, runs the elimination, verifies the result, and returns JSON together with a ready-made HTML step-by-step solution. The browser then shows the **Results**, **Verify** and **Steps** sections.

## 2. Purpose and objectives

These follow from the module docstring of `app.py`, the page text, and the design of the code:

- **Correctness:** produce the exact inverse, with no rounding error, and decide singularity exactly (no tolerance is needed).
- **Teaching:** show Gauss-Jordan elimination as a sequence of elementary matrices, $E_k\cdots E_2E_1A = I \Rightarrow A^{-1} = E_k\cdots E_2E_1$, and show the arithmetic of each row operation.
- **Honesty about singular matrices:** say clearly when no inverse exists and show the column where elimination fails.
- **Simple to run:** a single Python dependency (Flask), no build step, no database.

## 3. Key features

| Area | What the application does | Where |
|---|---|---|
| Matrix entry | Grid of $n\times n$ input cells with row and column numbers; size − / + (rows and columns change together, values are kept) | `static/script.js` → `renderMatrix`, `resizeMatrix` |
| Keyboard | Tab, arrow keys and Enter move between cells; Enter on the last cell or **Ctrl/⌘ + Enter** calculates | `handleKeydown` |
| Paste | Paste a block from a spreadsheet, CSV, or text such as `[1 2; 3 4]` into any cell; the matrix grows to fit (max 10×10) | `parsePasted`, `pastePlacement`, `handlePaste` |
| Quick fill | 7 built-in examples, **Random** (adjustable whole-number range), **Identity**, **Clear** | `EXAMPLES`, `fillRandom`, `fillIdentity` |
| Live validation | Empty cells (amber) and invalid cells (red), a tooltip on each cell, a "cells filled" counter | `validateValue`, `matrixIssues`, `updateStatus` |
| Results | Verdict, $A$ next to $A^{-1}$, the inverse with the common denominator factored out, **Fractions / Decimals** view, **Copy inverse**, and facts (determinant, size, steps, check) | `renderResults`; `factored`, `decimal_text` in `app.py` |
| Verify | $A\times A^{-1}$ and $A^{-1}\times A$, each compared exactly with $I$ | `renderVerification`; `/calculate` in `app.py` |
| Steps | One collapsible item per row operation: a plain-language sentence, the notation, the matrix before and after, **the arithmetic for each entry of the changed row**, and optionally $E_i$, $P_i$ and the row × column products of $E_iA_{i-1}$ | `solution_to_html`, `row_calculations`, `product_calculations` in `app.py` |
| Interface | Five workflow stages in the top bar, light/dark theme (saved in `localStorage`), "results are out of date" notice after edits, responsive layout, reduced-motion support | `static/script.js`, `static/style.css` |

## 4. Feature inventory

### 4.1 Status of each operation

| Operation | Status | Notes |
|---|---|---|
| Matrix inverse (Gauss-Jordan) | **Fully implemented** | `invert_with_elementary_matrices` |
| Elementary matrices $E_i$ for each row operation | **Fully implemented** | Built by applying the row operation to $I$ |
| Product of elementary matrices $P_k = E_k\cdots E_1$ | **Fully implemented** | Kept as a running product; it *is* the inverse |
| Elementary row operations (swap, scale, add a multiple) | **Fully implemented** | `do_row_operation`; chosen automatically, not by the user |
| Determinant | **Implemented as a by-product** | Computed during elimination; no separate determinant feature |
| Singularity detection | **Fully implemented** | Exact zero test on pivot candidates |
| Matrix multiplication | **Internal only** | `matmul` is used for verification; there is no user-facing "multiply two matrices" feature |
| Verification $AA^{-1} = A^{-1}A = I$ | **Fully implemented** | Inside the solver and again in `/calculate` |
| Arithmetic of each entry in a step | **Implemented for the left side ($A$)** | The new values of the right side ($P_i$) are shown, but their arithmetic is not written out |
| Entry-by-entry history across all steps | **Not implemented** | Each step shows only its own before/after |
| Matrix addition, subtraction, scalar multiplication, transpose | **Not implemented** | |
| Elementary *column* operations | **Not implemented** | |
| Inverses of elementary matrices | **Not implemented** | Not computed or displayed |
| LU factorization | **Not implemented** | |
| Solving linear systems $Ax=b$ | **Not implemented** | |
| User-chosen row operations | **Not implemented** | The page test `test_page_renders` asserts that no "Add operation" control exists |
| Multiple inversion methods (adjugate, LU) | **Not implemented** | The adjugate method exists only in the test suite, as an independent reference |

### 4.2 Feature details

**Matrix inverse**

- *Purpose:* find $A^{-1}$ such that $AA^{-1} = A^{-1}A = I$.
- *Input:* a JSON body `{"matrix": [[...], ...]}`, a square list of lists with each entry a number or string.
- *Processing:* `parse_matrix` → `invert_with_elementary_matrices` → verification → JSON response.
- *Output:* exact strings (`"-5/2"`), a decimal view (6 significant digits), an optional factored form $\frac{1}{d}N$, and step HTML.
- *Validation:* square shape, size 1 to 10, number format, range −1000 to 1000, at most 32 characters per entry.
- *Errors:* HTTP 400 with `{title, message, remedy}` (see §15).
- *Limitations:* see §17.

**Determinant (by-product)**

- *Formula:* $\det A = (-1)^{s}\prod_i p_i$, where $s$ is the number of row swaps and $p_i$ are the pivots before scaling.
- *Output:* the `determinant` and `determinant_decimal` fields; shown in the Results facts and verdict.
- *Singular case:* reported as exactly `0`.

**Step-by-step solution**

- *Generated by:* `solution_to_html(a, run)` on the server, as HTML.
- *Content:* see §13.

## 5. Technology stack

Only technologies present in the source are listed.

| Technology | Version evidence | Purpose | Where it is used |
|---|---|---|---|
| **Python 3** | Python 3.13.3 is installed on the development machine; f-strings and `next(..., None)` need Python 3.6+. The older docs say 3.10+ (not enforced anywhere) | Server, all mathematics | `app.py`, `launcher.py`, `tests/*.py` |
| **Flask** | `requirements.txt`: `Flask>=3.0,<4` (3.1.3 installed) | HTTP routing, JSON responses, Jinja2 templates, static files, error handlers | `app.py` (`Flask`, `jsonify`, `render_template`, `request`, `@app.route`, `@app.errorhandler`) |
| **Werkzeug** | Flask dependency (3.1.8 installed) | WSGI server for the launcher; `HTTPException` | `launcher.py` (`make_server`); `app.py` (`HTTPException`) |
| **Jinja2** | Flask dependency (3.1.6 installed) | Inserts `limits` and static URLs into the page | `templates/index.html` (`{{ limits \| tojson }}`, `url_for`) |
| `fractions.Fraction` (standard library) | — | Exact rational arithmetic | `app.py` throughout |
| `decimal.Decimal` (standard library) | — | Rounded decimal display without float overflow | `decimal_text` |
| `math.gcd`, `re`, `html.escape` (standard library) | — | LCM for the factored form; input regex; HTML escaping | `app.py` |
| `socket`, `threading`, `webbrowser`, `ctypes` (standard library) | — | Find a free port, open the browser, set the Windows console title | `launcher.py` |
| **HTML5 / CSS3** | — | Page structure; design system with custom properties, CSS grid, `color-mix()`, media queries | `templates/index.html`, `static/style.css` |
| **JavaScript (vanilla, ES5 style)** | `'use strict'`, no framework, no bundler | Input grid, client validation, `fetch` to the API, rendering, theme | `static/script.js` |
| **Google Fonts** | `<link>` in `index.html` | IBM Plex Sans (interface), IBM Plex Mono (numbers), Roboto (headings and italic `<var>` math) | `index.html`, `style.css` (`--sans`, `--mono`, `--serif`) |
| **unittest** (standard library) | — | Python test suite | `tests/test_inverse.py`, `tests/test_accuracy.py` |
| **Node.js `node:test`** | Node 22.16.0 installed; `node:test` needs Node 18+ | Unit tests for the pure browser helpers | `tests/test_frontend.js` |
| **NumPy** (optional, tests only) | Imported in a `try`, test skipped if missing | Independent floating-point cross-check | `tests/test_accuracy.py::test_large_vs_numpy` |
| Windows batch | — | One-click start on Windows | `start_windows.bat` |

There is **no** database, no external API, no authentication, no frontend framework, no build tool, no `package.json`, no container or deployment configuration, and no environment variables.

## 6. System architecture

The application is a classic two-tier local web app: a stateless Flask server does all the mathematics, and a static page handles input and display.

```mermaid
flowchart LR
    subgraph Browser
        HTML[templates/index.html<br/>page markup + window.LIMITS]
        JS[static/script.js<br/>state, validation, rendering]
        CSS[static/style.css<br/>themes, layout]
    end
    subgraph "Python process"
        L[launcher.py<br/>free port + open browser]
        A[app.py<br/>Flask app]
        P[parse_matrix / parse_number]
        S[invert_with_elementary_matrices]
        H[solution_to_html<br/>row_calculations<br/>product_calculations]
        V[matmul verification<br/>factored / decimal_text]
    end
    L --> A
    HTML --- JS
    HTML --- CSS
    JS -- "GET /" --> A
    JS -- "POST /calculate {matrix: strings}" --> A
    A --> P --> S --> H
    S --> V
    A -- "JSON + solution_html" --> JS
    HTML -. "fonts" .-> GF[(Google Fonts)]
```

**Components**

| Component | Responsibility |
|---|---|
| `launcher.py` | Picks port 5000, or a random free port if 5000 is taken, on `127.0.0.1`; starts Werkzeug's `make_server`; opens the browser after 1 s (unless `--no-browser` is given) |
| `app.py`, HTTP layer | Routes `/` and `/calculate`; handlers for 413 and 405; catches unexpected errors as 500 |
| `app.py`, parsing | Turns JSON values into `Fraction`s and enforces every input rule |
| `app.py`, algebra | `identity`, `matmul`, `do_row_operation`, `invert_with_elementary_matrices` |
| `app.py`, presentation | Notation (`row_operation_label`), sentences (`row_operation_explanation`), HTML of the steps, per-entry arithmetic, factored and decimal forms |
| `static/script.js` | All interaction; it does no matrix mathematics (stated in its header comment) |

The server keeps **no state** between requests. Each `/calculate` call is independent.

## 7. Project directory structure

The Git repository root contains a short `README.md` and the application folder `Inverse Matrix/`. This document lives in the application folder.

```
Inverse-Matrix-Operation/            Git repository root
├── README.md                        Short project description and VS Code run guide
└── Inverse Matrix/                  Application folder (run every command from here)
    ├── app.py                       Flask app: parsing, exact Gauss-Jordan, verification, step HTML, JSON API
    ├── launcher.py                  Starts the server on a free local port and opens the browser
    ├── start_windows.bat            Windows helper: installs Flask if needed, then runs launcher.py
    ├── requirements.txt             Flask>=3.0,<4
    ├── templates/
    │   └── index.html               Page markup; injects window.LIMITS from the server
    ├── static/
    │   ├── script.js                Browser UI and pure helpers (exported for Node tests)
    │   └── style.css                Design system, light/dark themes, responsive layout
    ├── tests/
    │   ├── test_inverse.py          11 regression tests (solver and endpoint)
    │   ├── test_accuracy.py         30 tests: textbook cases, adjugate and NumPy references, parsing, API
    │   └── test_frontend.js         8 Node tests for the browser helpers
    ├── ReadME.md                    This document
    ├── README.txt                   Older plain-text quick guide
    ├── MATHEMATICAL_METHODS.md      Earlier write-up of the method and proofs
    ├── SYSTEM_DOCUMENTATION.md      Earlier module and API notes
    ├── QA_REPORT.md                 Earlier test report
    ├── CHANGELOG.md                 Change history
    └── .claude/launch.json          Development-preview configuration (runs Flask on port 5000)
```

Also present but not part of the application: `__pycache__/` (compiled Python, committed to Git), and the empty folders `presentation/` and `.qodo/agents`, `.qodo/workflows` (empty folders are not tracked by Git).

## 8. Source code walkthrough

### 8.1 `app.py`

**Configuration constants**

| Name | Value | Meaning |
|---|---|---|
| `MAX_CONTENT_LENGTH` | 64 KiB | Largest request body Flask accepts (larger gives 413) |
| `MAX_DIMENSION` | 10 | Largest $n$ |
| `MIN_VALUE`, `MAX_VALUE` | −1000, 1000 | Allowed range of each entry (checked on the exact value) |
| `MAX_ENTRY_LENGTH` | 32 | Characters per entry |
| `DECIMAL_DIGITS` | 6 | Significant digits in the Decimal view |
| `NUMBER_RE` | `^[+-]?(?:\d+(?:\.\d*)?\|\.\d+\|\d+/\d+)$` | Integer, finite decimal (`5`, `-0.5`, `.5`, `5.`) or simple fraction (`-3/4`) |

**Classes and functions**

| Function / class | Responsibility |
|---|---|
| `InputError(title, message, remedy)` | A user-facing validation error; `to_dict()` becomes the JSON `error` object |
| `VerificationError` / `verify(cond, msg)` | Internal correctness checks. They use explicit `if` statements rather than `assert`, so they still run under `python -O` |
| `number_text(n)` | Exact text, `str(Fraction)`: `"3"`, `"-5/2"` |
| `decimal_text(n, digits=6)` | Decimal text computed with `Decimal` (not `float`), so huge or tiny values never overflow; trailing zeros are removed |
| `plain_number(n)` | Exact text with a typographic minus `−` |
| `parse_number(value, row, col)` | Validates and converts a single entry to `Fraction` |
| `parse_matrix(data)` | Validates the shape and size, and parses every entry |
| `identity(n)` | $n\times n$ identity of `Fraction`s |
| `matmul(a, b)` | Conventional triple-loop product of two matrices |
| `do_row_operation(matrix, op, target, source, multiplier)` | Returns a **copy** with one operation applied: `swap`, `scale`, `add` |
| `row_operation_label(...)` | Notation such as `R2 ← R2 − (5) R1` |
| `row_operation_explanation(...)` | A sentence such as *Subtract 5 × row 1 from row 2 to make the entry in column 1 zero.* |
| `invert_with_elementary_matrices(a)` | The solver (see §11). Returns `invertible`, `inverse`, `determinant`, `steps`, `reduced`, `failure_column` |
| `matrix_to_html`, `labeled_matrix`, `product_chain` | HTML for matrices and for chains such as $E_4E_3E_2E_1$ |
| `operand_text`, `lead_text`, `calc_item` | Format the numbers inside arithmetic (negatives and fractions in parentheses) |
| `row_calculations(step)` | The arithmetic on each entry of the changed row, e.g. `2 ÷ 2 = 1` |
| `product_calculations(step)` | The row × column products of $E_iA_{i-1}$ for the changed row(s) |
| `solution_to_html(a, run)` | Assembles the complete Steps HTML and its conclusion |
| `factored(matrix)` | Writes $M = \frac{1}{d}N$ with $N$ integral, where $d$ is the LCM of the denominators; returns `None` if $d = 1$ or $d > 10^6$ |
| `error_response(...)` | Builds an error JSON response |
| `index()` | `GET /`: renders the page with `limits` |
| `calculate()` | `POST /calculate`: the whole pipeline |
| `too_large`, `method_not_allowed` | 413 and 405 handlers that return JSON |

### 8.2 `static/script.js`

- **Pure helpers** (exported for Node at the bottom of the file): `validateValue`, `matrixIssues`, `parsePasted`, `pastePlacement`, `parseWhole`, `emptyMatrix`, `resized`, `formatMinus`, and the `EXAMPLES` list.
- **`startApp()`** holds a single `state` object:

  | Field | Meaning |
  |---|---|
  | `size`, `renderedSize` | Current $n$; the $n$ last drawn (used for "new cell" animations) |
  | `values` | $n\times n$ array of the raw strings typed by the user |
  | `randMin`, `randMax` | Range for **Random** (default −10 to 10) |
  | `showEmpty` | Whether empty cells are highlighted (turned on after a Calculate attempt) |
  | `result` | The last JSON reply from `/calculate` |
  | `stale` | `true` after the matrix is edited following a calculation |
  | `view` | `'exact'` or `'decimal'` for the Results section |
  | `busy` | `true` while a request is in progress |

- **Rendering:** `renderResults`, `renderVerification` and `renderSteps` (which inserts `solution_html` from the server), plus `renderResult` which shows the three sections and scrolls to them.
- **Network:** `solve()` sends `fetch('/calculate', {method: 'POST', body: JSON.stringify({matrix: state.values})})`. The entries are sent **as strings**, so `0.1` stays exact.
- **Other:** `copyInverse` (Clipboard API with a `textarea`/`execCommand` fallback), `toggleTheme` (saved under the `localStorage` key `matrix-theme`), `setupNav` (an `IntersectionObserver` highlights the current stage), and hover highlighting of affected rows inside steps.

### 8.3 `templates/index.html` and `static/style.css`

- `index.html` contains five sections: `#workspace` (Steps 1–2), `#result`, `#verification`, `#steps` (hidden until the first calculation), and `#method` ("How it works" reference). It sets `window.LIMITS = {{ limits | tojson }}`, so the browser and server share the same limits.
- `style.css` defines the design tokens (`--paper`, `--ink`, `--accent: #8eb50e`, …), a dark theme (both `prefers-color-scheme` and `[data-theme="dark"]`), matrix brackets drawn with CSS borders, breakpoints at 1080, 980, 860, 640 and 480 px, and `prefers-reduced-motion`.

### 8.4 `launcher.py` and `start_windows.bat`

- `find_free_port(5000)` tries to bind 5000, then port 0 (the OS picks a free port).
- `make_server('127.0.0.1', port, app)` listens on the loopback interface only.
- `start_windows.bat` uses `py -3` if available (otherwise `python`), installs `requirements.txt` if `import flask` fails, then runs `launcher.py`.

## 9. How the system works, end to end

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser (script.js)
    participant F as Flask (app.py)
    U->>B: types entries / pastes / picks an example
    B->>B: validateValue + matrixIssues (live)
    U->>B: Calculate inverse (button, Enter or Ctrl+Enter)
    alt client-side issues
        B-->>U: alert "The matrix is not complete yet" (+ Fill empty cells with 0)
    else all cells valid
        B->>F: POST /calculate {"matrix": [["2","1"],["5","3"]]}
        F->>F: parse_matrix → Fraction entries
        F->>F: invert_with_elementary_matrices (row ops, E_i, P_i, det, checks)
        F->>F: recompute A·A⁻¹ and A⁻¹·A, factored, decimal_text
        F->>F: solution_to_html (steps + per-entry arithmetic)
        F-->>B: 200 JSON
        B->>B: renderResults, renderVerification, renderSteps
        B-->>U: Results, Verify, Steps sections
    end
```

1. **Input:** the user fills the grid. Every keystroke updates `state.values` and re-runs `updateStatus()`.
2. **Client validation:** `validateValue` uses the same regex as the server and checks the range. If any cell fails, `solve()` stops and shows an alert. No request is sent.
3. **Request:** `fetch('/calculate')` sends the raw strings.
4. **Server validation:** `parse_matrix` repeats every check (the server never trusts the browser).
5. **Operation:** there is only one operation (inversion), so no operation selection takes place.
6. **Computation:** `invert_with_elementary_matrices` performs the elimination and records every step.
7. **Intermediate results:** each step stores `before`, `after`, `e` ($E_i$), `product` ($P_i$) and the operation's parameters.
8. **Final answer:** $P_k$ is the inverse; otherwise `failure_column` tells where it failed.
9. **Verification:** checked inside the solver (it raises on failure), and recomputed in `calculate()` for display.
10. **Formatting:** exact strings, decimals, factored form, step HTML.
11. **Display:** the browser builds the Results and Verify sections from the JSON, and inserts `solution_html` into Steps.

**Response format of `POST /calculate` (success)**

```json
{
  "success": true,
  "invertible": true,
  "size": 2,
  "matrix": [["2","1"],["5","3"]],
  "inverse": [["3","-1"],["-5","2"]],
  "inverse_decimal": [["3","-1"],["-5","2"]],
  "inverse_factored": null,
  "determinant": "1",
  "determinant_decimal": "1",
  "step_count": 4,
  "failure_column": null,
  "verification": {"right": [["1","0"],["0","1"]], "left": [["1","0"],["0","1"]], "right_ok": true, "left_ok": true},
  "solution_html": "<ol class=\"sol-steps\" ...>...</ol>..."
}
```

For a singular matrix: `"invertible": false`, `"inverse": null`, `"determinant": "0"`, `"failure_column": <column>`, `"verification": null`. This is still HTTP 200 with `"success": true`, because a singular matrix is a valid answer, not an error.

## 10. Mathematical operations

Only operations that exist in the code are described.

### 10.1 Exact number parsing

- **Definition:** convert the text of an entry into an exact rational number.
- **Algorithm (`parse_number`):** reject non-numbers and booleans → `str(value).strip()` → reject empty → check the length (≤ 32) and `NUMBER_RE` → `Fraction(raw)` → check the range $-1000 \le x \le 1000$.
- **Example:** `"0.1"` → `Fraction(1, 10)`; `"-3/4"` → `Fraction(-3, 4)`; `"5000/2"` → $2500$ → rejected (out of range).
- **Edge cases:** JSON numbers are accepted and converted through `str()`, so `0.1` becomes exactly $1/10$, not the binary float. `"1e3"`, `"3/-4"`, `"½"` and `"NaN"` are rejected; `"1/0"` raises `ZeroDivisionError`, which becomes *invalid fraction*.

### 10.2 Matrix multiplication (internal)

- **Formula:** $(AB)_{ij} = \sum_{k=1}^{n} a_{ik}b_{kj}$.
- **Algorithm (`matmul`):** a nested comprehension with `sum(..., Fraction(0))`; conventional $O(n^3)$.
- **Used for:** checking $E_iA_{i-1}$ and $E_iP_{i-1}$ at every step, the final checks $P_kA = I$ and $AP_k = I$, and the products displayed in Verify.
- **Not exposed** as a user operation.

### 10.3 Elementary row operations

`do_row_operation(matrix, op, target, source, multiplier)` returns a new matrix:

| `op` | Mathematics | Code |
|---|---|---|
| `swap` | $R_t \leftrightarrow R_s$ | swaps two rows of the copy |
| `scale` | $R_t \leftarrow cR_t$, $c\neq0$ | `[multiplier * x for x in row]` |
| `add` | $R_t \leftarrow R_t + cR_s$ | `[x + multiplier * y for x, y in zip(...)]` |

### 10.4 Elementary matrices and their product

- $E_i$ = `do_row_operation(identity(n), op, ...)`, i.e. the row operation applied to $I$.
- $P_0 = I$, $P_i = E_iP_{i-1}$ (implemented by applying the same row operation to $P_{i-1}$, and checked against `matmul(e, product)`).
- See §12.

### 10.5 Matrix inverse (Gauss-Jordan)

See §11.

### 10.6 Determinant (by-product of elimination)

- **Formula used:** a swap multiplies $\det$ by $-1$; scaling a row by $1/p$ divides it by $p$; adding a multiple of a row leaves it unchanged. Since the reduced matrix is $I$ with $\det I = 1$:
  $$\det A = (-1)^{s}\prod_{j=1}^{n} p_j$$
- **Code:** `determinant` starts at `1`, is negated on each swap, and is multiplied by each pivot `p` before scaling. If a column has no pivot, it returns `Fraction(0)`.
- **Example:** for $A=\begin{bmatrix}2&1\\5&3\end{bmatrix}$ the pivots are $2$ and $\tfrac12$ with no swaps, so $\det A = 2\cdot\tfrac12 = 1$, which matches $2\cdot3-1\cdot5 = 1$.

### 10.7 Factored form and decimal view

- `factored`: $d = \operatorname{lcm}$ of all denominators; returns $N = dA^{-1}$ (integers) when $1 < d \le 10^6$. Example: the "needs a row swap" example gives $A^{-1}=\frac{1}{13}\begin{bmatrix}-3&1&6\\6&-2&1\\1&4&-2\end{bmatrix}$.
- `decimal_text`: $\frac{p}{q}$ evaluated with `Decimal` at precision $6+4$, formatted with `.6g`. Examples from the tests: $1/3 \to$ `0.333333`, $10^{40}/3 \to$ `3.33333e+39`.

## 11. Detailed matrix inverse computation

**Method actually used:** Gauss-Jordan elimination with exact `Fraction` arithmetic, where each row operation is also built as an elementary matrix and multiplied into a running product. It does **not** use the adjugate formula, LU decomposition or any numerical library. (The adjugate method appears only in `tests/test_accuracy.py`, as an independent check.)

### 11.1 The algorithm in `invert_with_elementary_matrices(a)`

```text
left    ← copy of A            (the matrix being reduced, A_i)
product ← I                    (the running product P_i = E_i ··· E_1)
det     ← 1
for pivot_col in 0 .. n-1:
    pivot_row ← first r ≥ pivot_col with left[r][pivot_col] ≠ 0
    if none: return singular, failure_column = pivot_col + 1
    if pivot_row ≠ pivot_col: record swap(pivot_col, pivot_row); det ← −det
    p ← left[pivot_col][pivot_col];  det ← det · p
    if p ≠ 1: record scale(pivot_col, 1/p)
    for every row ≠ pivot_col with left[row][pivot_col] ≠ 0:
        record add(row, pivot_col, −left[row][pivot_col])
verify left = I,  product · A = I,  A · product = I
return inverse = product
```

`record(op, ...)` builds $E_i$, applies the operation to `left` and to `product`, **checks** that `matmul(e, before) == updated_left` and `matmul(e, product) == updated_product`, and appends a step dictionary: `index`, `op`, `description`, `explanation`, `e`, `before`, `after`, `product`, `affected`, `target`, `source`, `multiplier`.

### 11.2 Answers to the twelve questions

| # | Question | What the code does |
|---|---|---|
| 1 | How is the matrix received? | JSON `{"matrix": [[...]]}` read with `request.get_json(silent=True)`; anything that is not a dict gives *No matrix submitted* |
| 2 | How are dimensions validated? | `parse_matrix`: a non-empty list, $1\le n\le 10$, every row a list of length $n$ (square) |
| 3 | How is invertibility determined? | During elimination: if a column has no nonzero entry on or below the diagonal, $A$ is singular. The test is an **exact** `!= 0` on `Fraction`s, so there is no tolerance. It is *not* decided by computing the determinant first |
| 4 | How is the identity built? | `identity(n)`: `Fraction(int(i == j))` |
| 5 | How is the augmented matrix built? | Not as one array. The code keeps two matrices, `left` (starts as $A$) and `product` (starts as $I$), and applies every operation to both. This is equivalent to reducing $[A\mid I]$ |
| 6 | How is the pivot chosen? | The **first** nonzero entry at or below the diagonal. No partial pivoting by size is needed, because the arithmetic is exact |
| 7 | How are rows exchanged? | `swap` when the diagonal entry is 0 and a lower row has a nonzero entry |
| 8 | How are rows scaled? | `scale` by $1/p$ if $p \ne 1$, so the pivot becomes 1 |
| 9 | How are rows replaced? | `add` with multiplier $-a_{r,c}$ for each other row (above *and* below) with a nonzero entry in the pivot column |
| 10 | How is $I$ obtained? | Column by column, each column gets a 1 on the diagonal and 0 elsewhere; checked with `verify(left == identity(n))` |
| 11 | How is the inverse extracted? | It is `product` = $P_k = E_k\cdots E_1$ (the right half of $[I\mid A^{-1}]$) |
| 12 | How is it verified? | In the solver: $P_kA = I$ and $AP_k = I$ (raises `VerificationError` otherwise). In `calculate()`: both products are recomputed and returned with `right_ok` and `left_ok` |

### 11.3 Worked example with the actual arithmetic

$A = \begin{bmatrix}2&1\\5&3\end{bmatrix}$ (the "2 × 2 — whole-number inverse" example). The left-side arithmetic below is exactly what `row_calculations` prints. The right side shows what happens to $P$ (the identity half), which the app displays as a matrix in each step.

**Start:** $\left[\begin{array}{cc|cc}2&1&1&0\\5&3&0&1\end{array}\right]$

**Step 1: $R_1 \leftarrow \tfrac12 R_1$** (pivot of column 1 is 2, which is not 1)
- Row 1 (left): `2 ÷ 2 = 1`, `1 ÷ 2 = 1/2`
- Row 1 (right): $1 \div 2 = \tfrac12$, $0 \div 2 = 0$

$\left[\begin{array}{cc|cc}1&\tfrac12&\tfrac12&0\\5&3&0&1\end{array}\right]$

**Step 2: $R_2 \leftarrow R_2 - 5R_1$** (clear the 5 below the pivot)
- Row 2 (left): `5 − 5 × 1 = 0`, `3 − 5 × (1/2) = 1/2`
- Row 2 (right): $0 - 5\cdot\tfrac12 = -\tfrac52$, $1 - 5\cdot0 = 1$

$\left[\begin{array}{cc|cc}1&\tfrac12&\tfrac12&0\\0&\tfrac12&-\tfrac52&1\end{array}\right]$

**Step 3: $R_2 \leftarrow 2R_2$** (the pivot of column 2 is $\tfrac12$; dividing by $\tfrac12$ is not a division by a whole number, so the app prints it as a multiplication by $2$)
- Row 2 (left): `0 × 2 = 0`, `(1/2) × 2 = 1`
- Row 2 (right): $-\tfrac52\cdot2 = -5$, $1\cdot2 = 2$

$\left[\begin{array}{cc|cc}1&\tfrac12&\tfrac12&0\\0&1&-5&2\end{array}\right]$

**Step 4: $R_1 \leftarrow R_1 - \tfrac12R_2$** (clear the $\tfrac12$ above the pivot)
- Row 1 (left): `1 − (1/2) × 0 = 1`, `1/2 − (1/2) × 1 = 0`
- Row 1 (right): $\tfrac12 - \tfrac12(-5) = 3$, $0 - \tfrac12\cdot2 = -1$

$\left[\begin{array}{cc|cc}1&0&3&-1\\0&1&-5&2\end{array}\right] \Rightarrow A^{-1} = \begin{bmatrix}3&-1\\-5&2\end{bmatrix},\quad \det A = 2\cdot\tfrac12 = 1$

**Same steps as elementary matrices:**

$$E_1=\begin{bmatrix}\tfrac12&0\\0&1\end{bmatrix},\;
E_2=\begin{bmatrix}1&0\\-5&1\end{bmatrix},\;
E_3=\begin{bmatrix}1&0\\0&2\end{bmatrix},\;
E_4=\begin{bmatrix}1&-\tfrac12\\0&1\end{bmatrix},\qquad
E_4E_3E_2E_1 = \begin{bmatrix}3&-1\\-5&2\end{bmatrix}$$

The app's "Show as matrix multiplication" panel prints the row × column products of $E_iA_{i-1}$ for the changed row, for example for step 2:
`Row 2 of E2 × column 2 of A1: −5 × (1/2) = −5/2, 1 × 3 = 3 → −5/2 + 3 = 1/2`.

**Verification (as in the Verify section):**

$$c_{11} = 2\cdot3 + 1\cdot(-5) = 1,\quad c_{12} = 2\cdot(-1)+1\cdot2 = 0,\quad c_{21} = 5\cdot3+3\cdot(-5) = 0,\quad c_{22} = 5\cdot(-1)+3\cdot2 = 1$$

(The page shows the resulting product matrices $AA^{-1}$ and $A^{-1}A$ next to $I$; it does not print these individual sums.)

### 11.4 Special cases

| Case | Behaviour |
|---|---|
| **Zero pivot, nonzero entry below** | Row swap (example `[[0,2,1],[1,0,3],[2,1,0]]` starts with `R1 ↔ R2`) |
| **No pivot in a column** | Stops and returns `invertible: false`, `determinant: 0`, `failure_column`, and the partly `reduced` matrix. Example: `[[1,2,3],[4,5,6],[7,8,9]]` fails at column 3 |
| **Zero matrix** | Fails at column 1 with no steps |
| **Already the identity** | No steps; the Steps section says no row operations are needed |
| **1×1** | `[[-4]]` → one scale step → `[[-1/4]]` |
| **Ill-conditioned (Hilbert)** | Exact: $H_8^{-1}$ is computed with all-integer entries (tested) |
| **Tiny determinant** | $\det = 10^{-12}$ is correctly treated as invertible (tested); a float tolerance would get this wrong |
| **Floating-point precision** | Not applicable to the computation: no floats are used. Only the Decimal view rounds, for display |

## 12. Elementary matrices and row operations

### 12.1 The three types (Background, with the matching code)

| Type | Operation | Elementary matrix (from $I$) | $\det E$ | Inverse (Background) | Code |
|---|---|---|---|---|---|
| 1. Interchange | $R_i \leftrightarrow R_j$ | swap rows $i$ and $j$ of $I$ | $-1$ | itself | `swap` |
| 2. Scaling | $R_i \rightarrow kR_i$, $k\ne0$ | put $k$ at $(i,i)$ | $k$ | put $1/k$ at $(i,i)$ | `scale` |
| 3. Replacement | $R_i \rightarrow R_i + kR_j$ | put $k$ at $(i,j)$ | $1$ | put $-k$ at $(i,j)$ | `add` |

**In the app:** $E_i$ is always created by `do_row_operation(identity(n), ...)`, the "do the operation to $I$" rule. The app does **not** compute or display $E_i^{-1}$.

### 12.2 Pre- and post-multiplication (Background)

- **Pre-multiplication** $EA$ performs the *row* operation on $A$. This is what the app relies on and checks at every step: `matmul(e, before) == updated_left`.
  Example: $\begin{bmatrix}1&0\\-5&1\end{bmatrix}\begin{bmatrix}1&\tfrac12\\5&3\end{bmatrix} = \begin{bmatrix}1&\tfrac12\\0&\tfrac12\end{bmatrix}$ (row 2 minus 5 × row 1).
- **Post-multiplication** $AE$ performs the corresponding *column* operation. The app does **not** use or show column operations.

### 12.3 Order of operations

The product is built from the left: $P_i = E_iP_{i-1}$, so $P_k = E_k\cdots E_2E_1$ (the latest operation is on the left). The order matters because matrix multiplication is not commutative. The app shows the chain with `product_chain`, for example $E_4E_3E_2E_1A = I \Rightarrow A^{-1} = E_4E_3E_2E_1$. Long chains are shortened to $E_k\cdots E_1$ (after 4 factors in step labels, after 6 in the conclusion).

**Why a left inverse is enough (Background):** $P_kA = I$ makes $P_k$ a left inverse. For square matrices a left inverse is also a right inverse. The app checks both products anyway.

## 13. Computation and solution generation

**Approach used:** direct exact computation by a custom algorithm, with **rule-based, template-generated explanations** built from the structured step records of that same computation. No AI, no symbolic-math library and no external service is involved.

### 13.1 What each step in the Steps section contains (`solution_to_html`)

1. **Summary line:** `Step i`, the sentence from `row_operation_explanation`, the notation from `row_operation_label`, and the operation type (*Swap rows*, *Scale a row*, *Add a multiple of a row*).
2. **Before and after:** $A_{i-1} \to A_i$, with the affected rows marked (`data-hl`). Pointing at a highlighted row highlights it in every matrix of that step (mouse only).
3. **Row calculations (`row_calculations`):** one item per entry of the changed row of $A$:
   - scale by an integer divisor: `x ÷ p = y` (e.g. `−1 ÷ 2 = −1/2`)
   - scale by a non-integer factor: `x × m = y` (e.g. `(1/2) × 2 = 1`)
   - add/subtract: `x ± k × s = y`, or `x ± s = y` when $k=1$ (e.g. `3 − 5 × (1/2) = 1/2`)
   - swap: lists the new contents of both rows (`Row 1 takes the old row 2: [1, 0, 3]`)
4. **"Show as matrix multiplication" (collapsed):** $E_i$, $P_i$, and `product_calculations`, the row × column products of $E_iA_{i-1}$ for each changed row and every column, with a note that the other rows of $E_i$ are identity rows.
5. **Conclusion:** the proof formula $E_k\cdots E_1A = I \Rightarrow A^{-1} = E_k\cdots E_1$, or, for a singular matrix, the failing column and the reduced matrix.

### 13.2 How the explanations stay tied to the computation

- Every displayed number comes from the step dictionary that the solver itself created (`before`, `after`, `e`, `product`, `multiplier`).
- `row_calculations` takes the left operand from `before` and the result from `after`. The printed result is therefore the solver's actual value, not a separate recalculation.
- Each step's `e` is verified against the row operation when it is recorded.
- All dynamic numbers are passed through `html.escape`. Only internally generated markup (`<var>`, `<sub>`) is inserted unescaped.

### 13.3 Transparency features that do **not** exist

- No history of a single entry across all steps (each step shows only its own before/after).
- The right-side ($P_i$) values are shown, but not as written-out arithmetic.
- The Verify section shows the product matrices, not each $c_{ij}$ sum.
- No dedicated pivot-selection explanation beyond the step sentence (e.g. *Swap row 1 and row 2, because column 1 needs a nonzero number on the diagonal.*).

## 14. Data flow and system logic

### 14.1 Solver flow

```mermaid
flowchart TD
    S([parsed A]) --> I[left = A, product = I, det = 1]
    I --> C{next column c?}
    C -- no more columns --> V[verify left = I, PA = I, AP = I]
    V --> R([inverse = product])
    C -- yes --> F{nonzero entry in rows c..n-1 of column c?}
    F -- no --> X([singular: failure_column = c+1, det = 0])
    F -- yes, row r --> W{r = c?}
    W -- no --> SW[record swap R_c ↔ R_r, det = −det] --> P
    W -- yes --> P[p = pivot value, det = det × p]
    P --> SC{p = 1?}
    SC -- no --> SCL[record scale R_c ← 1/p · R_c] --> EL
    SC -- yes --> EL[for each other row with a nonzero entry: record add R_row ← R_row − a·R_c]
    EL --> C
```

### 14.2 Browser state flow

```mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> Editing: type / paste / resize / example (updateStatus)
    Editing --> Blocked: Calculate with invalid cells
    Blocked --> Editing: fix cells / Fill empty cells with 0
    Editing --> Busy: Calculate with valid cells
    Busy --> ShowingResult: 200 success
    Busy --> Editing: 4xx/5xx or network error (alert)
    ShowingResult --> Stale: edit matrix (markChanged)
    Stale --> Busy: Calculate again
    ShowingResult --> Editing: Start over (reset)
    Stale --> Editing: Start over (reset)
```

### 14.3 Data structures

| Data | Representation |
|---|---|
| Matrix on the server | `list[list[Fraction]]` |
| Step record | `dict` (see §11.1); every matrix in it is a full copy |
| Matrix in JSON | `list[list[str]]` of exact strings |
| Matrix in the browser | `state.values`: `list[list[str]]` of raw user text |
| Limits | Python constants → `limits` → `window.LIMITS` |

## 15. Input validation and error handling

### 15.1 Validation in two layers

| Rule | Browser (`validateValue`) | Server (`parse_number` / `parse_matrix`) |
|---|---|---|
| Not empty | `kind: 'empty'` (amber) | *Empty matrix entry* |
| Number format | same regex as the server | `NUMBER_RE` |
| Length ≤ 32 | yes | yes |
| Denominator ≠ 0 | "divides by zero" | `ZeroDivisionError` → *invalid fraction* |
| Range −1000…1000 | checked with JavaScript `Number` (floating point) | checked exactly on the `Fraction` |
| Square, $1\le n\le10$ | guaranteed by the grid | checked |
| Type | strings from inputs | rejects `bool`, `None`, lists, dicts |

The server is authoritative: it repeats every check, so a bypassed browser cannot send bad data.

### 15.2 Messages

| Situation | HTTP | `title` (from the code) |
|---|---|---|
| Body is not a JSON object | 400 | No matrix submitted |
| `matrix` missing, not a list, or empty | 400 | Matrix A is missing |
| More than 10 rows | 400 | Invalid matrix size |
| A row of the wrong length | 400 | Matrix A must be square |
| Bad entry / bad fraction | 400 | Invalid matrix entry |
| Empty entry | 400 | Empty matrix entry |
| Out of range | 400 | Value out of range |
| Body larger than 64 KiB | 413 | Request too large |
| `GET /calculate` | 405 | Method not allowed |
| Any unexpected exception (including a failed internal `verify`) | 500 | Calculation error (details go to the server log through `app.logger.exception`, never to the user) |
| Singular matrix | 200 | not an error: `invertible: false` |

Every error body is `{"success": false, "error": {"title", "message", "remedy"}}`.

**Browser-side messages** (`showAlert`): *The matrix is not complete yet* (with a **Fill empty cells with 0** action when cells are empty), *Some pasted values did not fit*, *Unexpected reply from the calculator* (non-JSON response), *Cannot reach the calculator* (network error).

## 16. Performance and computational complexity

Let $n$ be the matrix size and $k$ the number of steps. At most one swap and one scale per column plus one replacement per other row, so $k \le n^2 + n$; for a 10×10 matrix with no swaps, $k = 100$.

| Part | Implementation | Arithmetic operations |
|---|---|---|
| Parsing | one pass | $O(n^2)$ |
| One row operation (`do_row_operation`) | copies the whole matrix, changes one or two rows | $O(n^2)$ copying, $O(n)$ arithmetic |
| Per-step checks in `record` | two `matmul` calls | $O(n^3)$ per step |
| **Whole solver** | $O(n^2)$ steps × $O(n^3)$ checks | **$O(n^5)$**, dominated by the per-step verification. The elimination alone would be $O(n^3)$ |
| Final checks + display products | four `matmul` calls | $O(n^3)$ |
| Step HTML | 4 matrices + $O(n^2)$ products per step | $O(n^4)$ output size |
| Memory | every step stores full copies of `before`, `after`, `e`, `product` | $O(n^4)$ `Fraction`s |

**Numerical considerations:** `Fraction` operations are not constant-time. Numerators and denominators can grow (up to 63 characters per inverse entry for a random 10×10 matrix with entries up to ±1000), so the real cost grows faster than the operation count.

**Observed on the development machine** (Python 3.13.3, one run each, random 10×10 integer matrices, Flask test client):

| Entries | Steps | Response size | Step HTML | Time |
|---|---|---|---|---|
| −50…50 | 100 | ≈ 1.7 MB | ≈ 1.57 MB | ≈ 1.2 s |
| −1000…1000 | 100 | ≈ 2.0 MB | ≈ 1.84 MB | ≈ 1.2 s |

`tests/test_accuracy.py::test_max_size_performance` requires a 10×10 inversion (solver only) to finish in under 5 s.

**Strengths:** exact results, exact singularity test, every step checked. **Weaknesses:** redundant per-step matrix multiplications, large HTML for big matrices, and fraction growth.

## 17. System limitations

### Mathematical

- Only square matrices from $1\times1$ to $10\times10$; entries between −1000 and 1000 (both checked on the exact value).
- Only matrix inversion (with the determinant as a by-product). Everything marked "Not implemented" in §4.1 is unsupported.
- Rational numbers only: no irrational, complex or symbolic entries, and no scientific notation (`1e3`).
- Singular matrices are reported, not "pseudo-inverted".
- The Decimal view is rounded to 6 significant digits; the exact view is never rounded.
- Pivoting is "first nonzero". That is correct for exact arithmetic, but the step sequence can differ from hand methods that choose other pivots.

### Software

- Needs the local Python server; the page cannot work as a static file. Python and Flask are required.
- The server binds to `127.0.0.1` only (`launcher.py`, and the `app.run` default), so it is not reachable from other devices without changes.
- The launcher uses Werkzeug's development `make_server`; there is no production WSGI configuration.
- No storage: results disappear on reload; only the theme is saved in `localStorage`.
- Fonts load from Google Fonts. Offline, the page falls back to system fonts (`Segoe UI`, `system-ui`, `Consolas`, …).
- For 9×9 and 10×10 matrices the response is about 2 MB and takes about 1 s (see §16); long fractions make matrix cells scroll horizontally.
- Uses modern browser features (`fetch`, `IntersectionObserver`, CSS `color-mix()`, `:focus-visible`). The page skips the stage highlighting when `IntersectionObserver` is missing; other fallbacks were not verified.
- Row-trace highlighting uses `mouseover`, so it needs a mouse.

### Educational

- Every row operation is shown, with the arithmetic for each entry of the changed row of $A$.
- Not explained: the arithmetic of the right-hand side $P_i$, individual verification sums, and a cross-step history of an entry (see §13.3).
- Only one solution method (Gauss-Jordan with elementary matrices).
- Verification is automatic and exact.
- The explanations are generated from the actual computation records, using fixed sentence templates.

## 18. Installation and setup

**Prerequisites**

- Python 3 with `pip` (developed with 3.13.3; earlier project docs say 3.10+).
- A modern web browser.
- Optional, for the frontend tests: Node.js 18 or newer (`node:test`).
- Optional, for one cross-check test: NumPy.

**Install** (from the `Inverse Matrix` folder):

```powershell
python -m pip install -r requirements.txt
```

No environment variables or configuration files are needed. The limits are constants at the top of `app.py`.

## 19. Running the application

**Windows, one click:** double-click `start_windows.bat`.

**Any OS, with the launcher** (opens the browser; uses port 5000 or a free port):

```powershell
python launcher.py
```

Without opening a browser:

```powershell
python launcher.py --no-browser
```

**Directly with Flask** (always port 5000), then open `http://127.0.0.1:5000`:

```powershell
python app.py
```

Keep the terminal open while using the app; press Ctrl+C to stop it. There is no build step and no production deployment setup in the project.

## 20. Testing and validation

Run from the `Inverse Matrix` folder:

```powershell
python -m unittest discover -s tests -v
```

```powershell
node --test tests/test_frontend.js
```

(`node --test tests/` does not work with this folder layout on Node 22; pass the file.)

| Suite | Tests | What it covers |
|---|---|---|
| `test_inverse.py` → `ElementaryInverseTests` | 11 | 2×2, fractions, 3×3, row swap, singular, 1×1, exact decimals, identity (0 steps), JSON endpoint, non-square rejection, page rendering |
| `test_accuracy.py` → `TextbookCases` | 8 | Hand-verified inverses and determinants, diagonal and identity sizes, decimals, zero matrices, the classic singular matrix, tiny determinant, Hilbert matrices up to 8×8 |
| `test_accuracy.py` → `AgainstReference` | 5 | 150 random matrices vs an independent adjugate/cofactor implementation; random rank-deficient matrices; NumPy comparison for 6×6, 8×8, 10×10 (skipped without NumPy); $\prod E_i = A^{-1}$; 10×10 under 5 s |
| `test_accuracy.py` → `PlainLanguageSteps` | 4 | Exact wording of explanations; replaying $E_i$ reproduces each step; steps are collapsible in the HTML |
| `test_accuracy.py` → `Parsing` | 4 | Accepted and rejected formats, matrix shapes, `decimal_text` |
| `test_accuracy.py` → `Endpoint` | 9 | Payload fields, verification and factored form, singular payload, 400/405/413, non-JSON body, HTML escaping, 10×10 request |
| `test_frontend.js` | 8 | `validateValue`, `matrixIssues`, `parsePasted`, `pastePlacement`, `resized`, `parseWhole`, examples are valid |

All 41 Python tests and 8 Node tests pass on the development machine.

**Not covered by automated tests:** the exact output of `row_calculations` and `product_calculations` (the per-entry arithmetic text), the rendering and interaction code in `startApp()`, `launcher.py`, and browser/end-to-end behaviour. There are no end-to-end browser tests.

## 21. Security and data management

- **Input handling:** all input is validated on the server; numbers are parsed with a strict regex before `Fraction` is called; the request body is capped at 64 KiB; entries are capped at 32 characters and the size at 10×10, which limits the computation cost.
- **Output encoding:** numbers inserted into HTML pass through `html.escape` on the server and `esc()` in the browser; a test checks that `<script>` is not echoed back.
- **Errors:** internal details are logged on the server, not sent to the user.
- **Storage:** nothing is stored on the server; no database, no files, no cookies, no sessions. The browser stores only the theme (`localStorage['matrix-theme']`).
- **Network:** the server listens on `127.0.0.1`. The only external requests are the Google Fonts stylesheet and font files (`fonts.googleapis.com`, `fonts.gstatic.com`), which share the visitor's IP address with Google. Matrix data never leaves the machine.
- **Secrets / auth:** there are no API keys, environment variables or authentication.
- **Dependencies:** Flask and its dependencies (Werkzeug, Jinja2, …) only.

## 22. Known issues

Found while preparing this document:

1. Two server messages still say "Find inverse" (*Enter Matrix A and press Find inverse.* and *Use the Find inverse button in the app.*), but the button is labelled **Calculate inverse**.
2. `__pycache__/app.cpython-313.pyc` is committed to Git, and there is no `.gitignore`.
3. Some earlier documents are out of date: `SYSTEM_DOCUMENTATION.md`, `CHANGELOG.md` and the previous README name fonts (Source Serif 4, Space Grotesk, Inter, JetBrains Mono) that the stylesheet no longer uses, and comments in `style.css` call the accent "vermilion" although it is lime (`#8eb50e`). The repository-root `README.md` points to a folder in `Downloads`.
4. The browser's range check uses floating-point `Number`. The server's exact check decides in the end, so at worst the browser and server disagree about a value right at the ±1000 limit.
5. The per-step verification makes the solver $O(n^5)$ (see §16).
6. `presentation/` and `.qodo/` are empty folders.

## 23. Future improvements (recommendations)

These are **not** features of the current application.

- Write out the right-side ($P_i$, identity half) arithmetic next to the left side, so the full $[A\mid I]$ row is explained.
- Show each $c_{ij}$ sum in the Verify section.
- Keep a per-entry history across steps (click a number to see how it changed).
- Explain pivot selection more explicitly (which entries were examined and why one was chosen).
- Add more operations: determinant as a feature, transpose, matrix products, solving $Ax=b$, LU factorization, inverses of elementary matrices, and the adjugate method as a second solution path.
- Move the per-step `matmul` checks behind a debug flag, or check only the changed rows, to bring the solver back to $O(n^3)$.
- Add tests for `row_calculations` and `product_calculations`, and browser end-to-end tests.
- Add a `.gitignore` (`__pycache__/`), fix the "Find inverse" wording, and update the older documents.
- Bundle the fonts locally for fully offline use.

## 24. Contributing

The project has no contribution guide. If you change the code:

- Keep all mathematics in `app.py` with `Fraction`; the browser should only collect input and display results.
- Keep the browser limits in sync through `window.LIMITS` (do not hard-code them in JavaScript).
- Run both test commands in §20 before committing.

## 25. License

The repository contains no license file, so no license is stated here. Add a `LICENSE` file to define the terms of use.

## 26. Acknowledgments

Built with [Flask](https://flask.palletsprojects.com/) and the Python standard library (`fractions`, `decimal`). Fonts: IBM Plex Sans, IBM Plex Mono and Roboto, served by Google Fonts.
