"""A small Excel formula evaluator for the formulas of the NSO report workbooks (Module 8, README §8 F35).

The status-report tables and annexures are produced in Excel by chains of workbooks whose cells are COUNTIFS /
SUMIFS / AVERAGEIFS / IF / ROUND ... formulas over the RC7 data. Module 8 keeps those formulas (copied from the
reference workbooks by tools/make_status_report_model.py) and evaluates them here against the app's own data, so the
numbers come out of the same process as in Excel.

Model: books (alias -> Book) of sheets. A FormulaSheet holds cells as written in Excel ('=...' or a constant); an
ArraySheet holds values computed natively (big row-wise data sheets). A reference '[n]Sheet!A1' to another
workbook goes through the book's link table (n -> alias); a book that is not in the model reads as blank cells.

Supported: + - * / ^ & % = <> < > <= >=, unary -, ranges, and the functions in FUNCTIONS. Excel semantics kept:
blank = 0 in arithmetic and "" in text, a formula whose result is a blank cell gives 0, IF evaluates only the
branch taken, text compares without case, errors propagate (#DIV/0!, #VALUE!, ...).
"""
from __future__ import annotations

import math
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

import numpy as np
from openpyxl.formula.tokenizer import Token, Tokenizer
from openpyxl.utils import column_index_from_string

sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))


class XLError(str):
    """An Excel error value ('#DIV/0!', '#VALUE!', ...)."""


DIV0, VALUE, NA, REF, NUM, NAME = (XLError(e) for e in ("#DIV/0!", "#VALUE!", "#N/A", "#REF!", "#NUM!", "#NAME?"))
_ERRORS = {e: e for e in (DIV0, VALUE, NA, REF, NUM, NAME, XLError("#NULL!"))}


class _Raise(Exception):
    def __init__(self, err: XLError):
        self.err = err


# ---------------------------------------------------------------- sheets and books
class Sheet:
    def get(self, r: int, c: int, engine: "Engine"):
        raise NotImplementedError

    def block(self, r1: int, c1: int, r2: int, c2: int, engine: "Engine") -> np.ndarray:
        out = np.empty((r2 - r1 + 1, c2 - c1 + 1), dtype=object)
        for i, r in enumerate(range(r1, r2 + 1)):
            for j, c in enumerate(range(c1, c2 + 1)):
                out[i, j] = self.get(r, c, engine)
        return out


class FormulaSheet(Sheet):
    """Cells as in Excel: {(row, col): '=formula' | constant}; formulas are evaluated once, on demand."""

    def __init__(self, book: str, name: str, cells: dict[tuple[int, int], object]):
        self.book, self.name, self.cells = book, name, cells
        self.values: dict[tuple[int, int], object] = {}
        self._busy: set[tuple[int, int]] = set()
        self.max_row = max((r for r, _ in cells), default=0)

    def get(self, r, c, engine):
        key = (r, c)
        if key in self.values:
            return self.values[key]
        raw = self.cells.get(key)
        if not (isinstance(raw, str) and raw.startswith("=")):
            return raw
        if key in self._busy:                      # circular reference: Excel shows 0
            return 0.0
        self._busy.add(key)
        try:
            v = engine.formula(raw, self.book, self.name, r, c)
        finally:
            self._busy.discard(key)
        if v is None:
            v = 0.0
        self.values[key] = v
        return v

    def block(self, r1, c1, r2, c2, engine):
        out = np.empty((r2 - r1 + 1, c2 - c1 + 1), dtype=object)
        if (r2 - r1 + 1) * (c2 - c1 + 1) > 4 * max(len(self.cells), 1):        # sparse: only the cells there
            for (r, c) in self.cells:
                if r1 <= r <= r2 and c1 <= c <= c2:
                    out[r - r1, c - c1] = self.get(r, c, engine)
            return out
        return super().block(r1, c1, r2, c2, engine)


class ArraySheet(Sheet):
    """Values computed natively: {col: np.ndarray indexed by row (index 0 unused)}; missing = blank."""

    def __init__(self, columns: dict[int, np.ndarray]):
        self.columns = columns

    def get(self, r, c, engine):
        a = self.columns.get(c)
        if a is None or r >= len(a):
            return None
        v = a[r]
        if isinstance(v, (float, np.floating)) and math.isnan(v):
            return None
        return v.item() if isinstance(v, np.generic) else v

    def block(self, r1, c1, r2, c2, engine):
        out = np.empty((r2 - r1 + 1, c2 - c1 + 1), dtype=object)
        for j, c in enumerate(range(c1, c2 + 1)):
            a = self.columns.get(c)
            if a is None:
                continue
            part = a[r1:r2 + 1]
            out[:len(part), j] = [None if (isinstance(v, float) and math.isnan(v)) else v for v in part.tolist()]
        return out


class Book:
    def __init__(self, alias: str, sheets: dict[str, Sheet] | None = None, links: dict[str, str | None] | None = None):
        self.alias = alias
        self.sheets: dict[str, Sheet] = dict(sheets or {})
        self.links: dict[str, str | None] = dict(links or {})       # '[n]' index -> book alias


# ---------------------------------------------------------------- parsing
_REF = re.compile(r"^(?:(?:'(?P<q>(?:[^']|'')+)'|(?P<s>[^'!]+))!)?(?P<a>\$?[A-Z]{1,3}\$?\d+|\$?[A-Z]{1,3}:\$?[A-Z]{1,3}|\$?\d+:\$?\d+)"
                  r"(?::(?P<b>\$?[A-Z]{1,3}\$?\d+))?$")
_CELL = re.compile(r"^(\$?)([A-Z]{1,3})(\$?)(\d+)$")
_BOOK = re.compile(r"^\[(\d+)\](.*)$")
_PREC = {":": 8, "%": 7, "^": 6, "*": 5, "/": 5, "+": 4, "-": 4, "&": 3,
         "=": 2, "<>": 2, "<": 2, ">": 2, "<=": 2, ">=": 2}


def _cell(text: str):
    m = _CELL.match(text)
    return (int(m.group(4)), bool(m.group(3)), column_index_from_string(m.group(2)), bool(m.group(1)))


def _ref_node(value: str, row: int, col: int):
    m = _REF.match(value)
    if not m:
        return ("name", value)
    sheet = m.group("q").replace("''", "'") if m.group("q") else m.group("s")
    book = None
    if sheet:
        b = _BOOK.match(sheet)
        if b:
            book, sheet = b.group(1), b.group(2)
    a, b2 = m.group("a"), m.group("b")
    if ":" in a:                                         # whole columns / rows are not used by the workbooks
        return ("name", value)
    r1, r1a, c1, c1a = _cell(a)
    r2, r2a, c2, c2a = _cell(b2) if b2 else (r1, r1a, c1, c1a)
    rel = lambda v, absolute, base: (v, True) if absolute else (v - base, False)
    return ("ref", book, sheet, rel(r1, r1a, row), rel(c1, c1a, col), rel(r2, r2a, row), rel(c2, c2a, col),
            b2 is not None)


class _Parser:
    def __init__(self, tokens: list[Token], row: int, col: int):
        self.t = [x for x in tokens if x.type != Token.WSPACE]
        self.i, self.row, self.col = 0, row, col

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def expr(self, min_prec: int = 0):
        left = self.unary()
        while True:
            tok = self.peek()
            if tok is None:
                return left
            if tok.type == Token.OP_POST:            # %
                self.take()
                left = ("pct", left)
                continue
            if tok.type != Token.OP_IN:
                return left
            prec = _PREC[tok.value]
            if prec < min_prec:
                return left
            self.take()
            right = self.expr(prec + (0 if tok.value == "^" else 1))
            left = ("op", tok.value, left, right)

    def unary(self):
        tok = self.peek()
        if tok is not None and tok.type == Token.OP_PRE:
            self.take()
            node = self.expr(_PREC["%"])                 # Excel: negation binds tighter than ^
            return ("neg", node) if tok.value == "-" else node
        return self.primary()

    def primary(self):
        tok = self.take()
        if tok.type == Token.OPERAND:
            if tok.subtype == Token.NUMBER:
                return ("v", float(tok.value))
            if tok.subtype == Token.TEXT:
                return ("v", tok.value[1:-1].replace('""', '"'))
            if tok.subtype == Token.LOGICAL:
                return ("v", tok.value.upper() == "TRUE")
            if tok.subtype == Token.ERROR:
                return ("v", _ERRORS.get(tok.value, XLError(tok.value)))
            return _ref_node(tok.value, self.row, self.col)
        if tok.type == Token.FUNC and tok.subtype == Token.OPEN:
            name = tok.value[:-1].upper().replace("_XLFN.", "")
            args = []
            nxt = self.peek()
            if nxt is not None and nxt.type == Token.FUNC and nxt.subtype == Token.CLOSE:
                self.take()
                return ("fn", name, args)
            while True:
                nxt = self.peek()
                if nxt.type == Token.SEP or (nxt.type == Token.FUNC and nxt.subtype == Token.CLOSE):
                    args.append(("blank",))
                else:
                    args.append(self.expr())
                nxt = self.take()
                if nxt.type == Token.FUNC and nxt.subtype == Token.CLOSE:
                    return ("fn", name, args)
        if tok.type == Token.PAREN and tok.subtype == Token.OPEN:
            node = self.expr()
            self.take()                                    # ')'
            return node
        raise ValueError(f"unexpected token {tok.value!r}")


_KEY_REF = re.compile(r"(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\d(])")
_QUOTED = re.compile(r"(\"(?:[^\"]|\"\")*\"|'(?:[^']|'')*')")


def _relative_key(formula: str, row: int, col: int) -> str:
    """The formula with its cell references written relative to (row, col): equal keys = same AST."""
    parts = _QUOTED.split(formula)
    for i in range(0, len(parts), 2):                     # outside quotes only
        def sub(m):
            ci, ri = column_index_from_string(m.group(2)), int(m.group(4))
            return (f"C{ci}" if m.group(1) else f"C[{ci - col}]") + (f"R{ri}" if m.group(3) else f"R[{ri - row}]")
        parts[i] = re.sub(r"(?<![A-Za-z_\]])" + _KEY_REF.pattern, sub, parts[i])
    return "".join(parts)


_ast_cache: dict[str, tuple] = {}


def parse(formula: str, row: int, col: int) -> tuple:
    key = _relative_key(formula, row, col)
    node = _ast_cache.get(key)
    if node is None:
        tok = Tokenizer(formula)
        node = _Parser(tok.items, row, col).expr()
        _ast_cache[key] = node
    return node


# ---------------------------------------------------------------- values
def _num(v):
    """Scalar -> float for arithmetic (blank 0, TRUE 1, numeric text), else raise #VALUE!."""
    if v is None:
        return 0.0
    if isinstance(v, XLError):
        raise _Raise(v)
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    s = str(v).strip()
    try:
        return float(s)
    except ValueError:
        raise _Raise(VALUE)


def text(v) -> str:
    """Excel's text form of a value (General format)."""
    if v is None:
        return ""
    if isinstance(v, XLError):
        raise _Raise(v)
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float, np.integer, np.floating)):
        f = float(v)
        if f == int(f) and abs(f) < 1e15:
            return str(int(f))
        s = f"{f:.15g}"
        if "e" in s:
            return s.upper().replace("E+", "E+")
        return s
    return str(v)


def _is_num(v) -> bool:
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool)


def _cmp_key(v):
    """Excel ordering: numbers < text < logical; blank compares as 0 / ""."""
    if isinstance(v, bool):
        return (2, v)
    if _is_num(v):
        return (0, float(v))
    return (1, str(v).lower())


def _compare(op: str, a, b) -> bool:
    for v in (a, b):
        if isinstance(v, XLError):
            raise _Raise(v)
    if a is None:
        a = "" if isinstance(b, str) else (False if isinstance(b, bool) else 0.0)
    if b is None:
        b = "" if isinstance(a, str) else (False if isinstance(a, bool) else 0.0)
    ka, kb = _cmp_key(a), _cmp_key(b)
    return {"=": ka == kb, "<>": ka != kb, "<": ka < kb, ">": ka > kb, "<=": ka <= kb, ">=": ka >= kb}[op]


def xl_round(x: float, digits: int) -> float:
    if x == 0 or math.isinf(x) or math.isnan(x):
        return x
    q = Decimal(1).scaleb(-digits)
    return float(Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_UP))


class Range:
    def __init__(self, book: str, sheet: str, r1: int, c1: int, r2: int, c2: int):
        self.book, self.sheet, self.r1, self.c1, self.r2, self.c2 = book, sheet, r1, c1, r2, c2

    @property
    def key(self):
        return (self.book, self.sheet, self.r1, self.c1, self.r2, self.c2)


# ---------------------------------------------------------------- criteria (COUNTIFS ...)
_CRIT = re.compile(r"^(<=|>=|<>|=|<|>)?(.*)$", re.S)


def _criterion_mask(nums: np.ndarray, texts: np.ndarray, blank: np.ndarray, crit) -> np.ndarray:
    if isinstance(crit, XLError):
        raise _Raise(crit)
    if crit is None:
        crit = 0.0
    if isinstance(crit, bool):
        crit = "TRUE" if crit else "FALSE"
    if _is_num(crit):
        return nums == float(crit)
    m = _CRIT.match(str(crit))
    op, operand = m.group(1) or "=", m.group(2)
    try:
        val = float(operand)
        is_number = operand.strip() != ""
    except ValueError:
        val, is_number = None, False
    if is_number:
        with np.errstate(invalid="ignore"):
            if op == "=":
                return nums == val
            if op == "<>":
                return ~(nums == val)
            return {"<": nums < val, ">": nums > val, "<=": nums <= val, ">=": nums >= val}[op]
    low = operand.lower()
    if operand == "":
        return blank if op == "=" else ~blank
    if any(ch in low for ch in "*?"):
        rx = re.compile("^" + re.escape(low).replace(r"\*", ".*").replace(r"\?", ".") + "$", re.S)
        hit = np.array([t is not None and bool(rx.match(t)) for t in texts], dtype=bool)
    else:
        hit = np.array([t == low for t in texts], dtype=bool)
    if op == "=":
        return hit
    if op == "<>":
        return ~hit
    cmp = np.array([t is not None and {"<": t < low, ">": t > low, "<=": t <= low, ">=": t >= low}[op]
                    for t in texts], dtype=bool)
    return cmp


# ---------------------------------------------------------------- engine
class Engine:
    def __init__(self, books: dict[str, Book]):
        self.books = books
        self.missing: set[str] = set()                   # 'book!sheet' read as blank
        self._arrays: dict[tuple, tuple] = {}

    # ---------------- cells
    def sheet(self, book: str | None, name: str) -> Sheet | None:
        b = self.books.get(book) if book else None
        s = b.sheets.get(name) if b else None
        if s is None:
            self.missing.add(f"{book}!{name}")
        return s

    def value(self, book: str, sheet: str, row: int, col: int):
        s = self.sheet(book, sheet)
        return s.get(row, col, self) if s else None

    def formula(self, raw: str, book: str, sheet: str, row: int, col: int):
        node = parse(raw if raw.startswith("=") else "=" + raw, row, col)
        try:
            v = self._scalar(self.ev(node, (book, sheet, row, col)), (book, sheet, row, col))
        except _Raise as e:
            return e.err
        except ZeroDivisionError:
            return DIV0
        return v

    # ---------------- evaluation
    def _target(self, node, ctx):
        _, bk, sh, (r1, a1), (c1, b1), (r2, a2), (c2, b2), _is_range = node
        book, sheet, row, col = ctx
        if bk is not None:
            book = self.books[book].links.get(bk) if book in self.books else None
            if book is None:
                book = f"?[{bk}]"
        sheet = sheet if sh is None else sh
        rr1, cc1 = (r1 if a1 else row + r1), (c1 if b1 else col + c1)
        rr2, cc2 = (r2 if a2 else row + r2), (c2 if b2 else col + c2)
        return Range(book, sheet, min(rr1, rr2), min(cc1, cc2), max(rr1, rr2), max(cc1, cc2))

    def ev(self, node, ctx):
        kind = node[0]
        if kind == "v":
            return node[1]
        if kind == "ref":
            rg = self._target(node, ctx)
            if rg.r1 == rg.r2 and rg.c1 == rg.c2 and not node[7]:
                return self.value(rg.book, rg.sheet, rg.r1, rg.c1)
            return rg
        if kind == "op":
            return self._op(node[1], node[2], node[3], ctx)
        if kind == "neg":
            return -_num(self._scalar(self.ev(node[1], ctx), ctx))
        if kind == "pct":
            return _num(self._scalar(self.ev(node[1], ctx), ctx)) / 100
        if kind == "fn":
            fn = FUNCTIONS.get(node[1])
            if fn is None:
                raise _Raise(NAME)
            return fn(self, node[2], ctx)
        if kind == "blank":
            return None
        if kind == "name":
            raise _Raise(NAME)
        raise ValueError(kind)

    def _scalar(self, v, ctx):
        """A range used where one value is expected: Excel's implicit intersection with the formula's row/col."""
        if isinstance(v, Range):
            _, _, row, col = ctx
            if v.r1 == v.r2 and v.c1 == v.c2:
                return self.value(v.book, v.sheet, v.r1, v.c1)
            if v.c1 == v.c2 and v.r1 <= row <= v.r2:
                return self.value(v.book, v.sheet, row, v.c1)
            if v.r1 == v.r2 and v.c1 <= col <= v.c2:
                return self.value(v.book, v.sheet, v.r1, col)
            raise _Raise(VALUE)
        return v

    def arg(self, node, ctx):
        v = self._scalar(self.ev(node, ctx), ctx)
        if isinstance(v, XLError):
            raise _Raise(v)
        return v

    def _op(self, op, a, b, ctx):
        x = self._scalar(self.ev(a, ctx), ctx)
        y = self._scalar(self.ev(b, ctx), ctx)
        if op == "&":
            return text(x) + text(y)
        if op in ("=", "<>", "<", ">", "<=", ">="):
            return _compare(op, x, y)
        p, q = _num(x), _num(y)
        if op == "+":
            return p + q
        if op == "-":
            return p - q
        if op == "*":
            return p * q
        if op == "/":
            if q == 0:
                raise _Raise(DIV0)
            return p / q
        if op == "^":
            try:
                return float(p ** q)
            except (OverflowError, ZeroDivisionError):
                raise _Raise(NUM)
        raise ValueError(op)

    # ---------------- ranges
    def block(self, rg: Range) -> np.ndarray:
        s = self.sheet(rg.book, rg.sheet)
        if s is None:
            return np.full((rg.r2 - rg.r1 + 1, rg.c2 - rg.c1 + 1), None, dtype=object)
        return s.block(rg.r1, rg.c1, rg.r2, rg.c2, self)

    def arrays(self, rg: Range):
        """(numbers with NaN, lower-case texts or None, blank mask) of a range, flattened; cached."""
        hit = self._arrays.get(rg.key)
        if hit is None:
            vals = self.block(rg).ravel()
            nums = np.full(len(vals), np.nan)
            texts = np.empty(len(vals), dtype=object)
            blank = np.zeros(len(vals), dtype=bool)
            for i, v in enumerate(vals.tolist()):
                if v is None:
                    blank[i] = True
                elif isinstance(v, bool):
                    texts[i] = "true" if v else "false"
                elif _is_num(v):
                    nums[i] = float(v)
                elif isinstance(v, XLError):
                    texts[i] = None
                else:
                    texts[i] = str(v).lower()
            hit = (nums, texts, blank, vals)
            self._arrays[rg.key] = hit
        return hit

    def numbers_in(self, node, ctx) -> list[float]:
        """Numbers of an argument as SUM / MAX / STDEV see them: from ranges only numbers; scalars coerced."""
        v = self._target(node, ctx) if node[0] == "ref" else self.ev(node, ctx)    # a reference: like a range
        if isinstance(v, Range):
            vals = self.arrays(v)[3]
            out = []
            for x in vals.tolist():
                if isinstance(x, XLError):
                    raise _Raise(x)
                if _is_num(x):
                    out.append(float(x))
            return out
        if node[0] == "blank" or v is None:
            return []
        return [_num(v)]


# ---------------------------------------------------------------- functions
def _crit_mask(e: Engine, pairs, ctx) -> tuple[np.ndarray, int]:
    mask, size = None, None
    for rnode, cnode in pairs:
        rg = e.ev(rnode, ctx)
        if not isinstance(rg, Range):
            raise _Raise(VALUE)
        nums, texts, blank, _ = e.arrays(rg)
        crit = e._scalar(e.ev(cnode, ctx), ctx)
        m = _criterion_mask(nums, texts, blank, crit)
        if mask is None:
            mask, size = m, len(m)
        elif len(m) != size:
            raise _Raise(VALUE)
        else:
            mask = mask & m
    return mask, size


def _pairs(args):
    return list(zip(args[0::2], args[1::2]))


def f_countifs(e, args, ctx):
    mask, _ = _crit_mask(e, _pairs(args), ctx)
    return float(mask.sum())


def _sum_range(e, node, ctx):
    rg = e.ev(node, ctx)
    if not isinstance(rg, Range):
        raise _Raise(VALUE)
    return e.arrays(rg)


def f_sumifs(e, args, ctx):
    nums, _, _, _ = _sum_range(e, args[0], ctx)
    mask, _ = _crit_mask(e, _pairs(args[1:]), ctx)
    return float(np.nansum(np.where(mask[:len(nums)], nums, np.nan))) if mask.any() else 0.0


def f_averageifs(e, args, ctx):
    nums, _, _, _ = _sum_range(e, args[0], ctx)
    mask, _ = _crit_mask(e, _pairs(args[1:]), ctx)
    sel = nums[mask[:len(nums)] & ~np.isnan(nums)]
    if len(sel) == 0:
        raise _Raise(DIV0)
    return float(sel.mean())


def f_countif(e, args, ctx):
    return f_countifs(e, args, ctx)


def f_sumif(e, args, ctx):
    if len(args) == 3:
        return f_sumifs(e, [args[2], args[0], args[1]], ctx)
    return f_sumifs(e, [args[0], args[0], args[1]], ctx)


def f_if(e, args, ctx):
    cond = e.arg(args[0], ctx)
    if isinstance(cond, str):
        if cond.upper() in ("TRUE", "FALSE"):
            cond = cond.upper() == "TRUE"
        else:
            raise _Raise(VALUE)
    truth = bool(_num(cond))
    if truth:
        return e._scalar(e.ev(args[1], ctx), ctx) if len(args) > 1 and args[1][0] != "blank" else (0.0 if len(args) > 1 else True)
    if len(args) > 2:
        return e._scalar(e.ev(args[2], ctx), ctx) if args[2][0] != "blank" else 0.0
    return False


def f_iferror(e, args, ctx):
    try:
        v = e._scalar(e.ev(args[0], ctx), ctx)
    except _Raise:
        v = DIV0
    if isinstance(v, XLError):
        return e._scalar(e.ev(args[1], ctx), ctx)
    return v


def f_iserror(e, args, ctx):
    try:
        v = e._scalar(e.ev(args[0], ctx), ctx)
    except _Raise:
        return True
    return isinstance(v, XLError)


def _logicals(e, args, ctx) -> list[bool]:
    out = []
    for a in args:
        if a[0] == "blank":
            out.append(False)
            continue
        v = e._target(a, ctx) if a[0] == "ref" else e.ev(a, ctx)
        if isinstance(v, Range):
            for x in e.arrays(v)[3].tolist():
                if isinstance(x, XLError):
                    raise _Raise(x)
                if isinstance(x, bool) or _is_num(x):
                    out.append(bool(x))
            continue
        if isinstance(v, XLError):
            raise _Raise(v)
        if isinstance(v, str):
            if v.upper() in ("TRUE", "FALSE"):
                out.append(v.upper() == "TRUE")
                continue
            raise _Raise(VALUE)
        out.append(bool(_num(v)))
    return out


def f_and(e, args, ctx):
    vals = _logicals(e, args, ctx)
    if not vals:
        raise _Raise(VALUE)
    return all(vals)


def f_or(e, args, ctx):
    vals = _logicals(e, args, ctx)
    if not vals:
        raise _Raise(VALUE)
    return any(vals)


def f_not(e, args, ctx):
    return not bool(_num(e.arg(args[0], ctx)))


def _all_numbers(e, args, ctx) -> list[float]:
    out = []
    for a in args:
        out.extend(e.numbers_in(a, ctx))
    return out


def f_sum(e, args, ctx):
    return float(sum(_all_numbers(e, args, ctx)))


def f_max(e, args, ctx):
    v = _all_numbers(e, args, ctx)
    return max(v) if v else 0.0


def f_min(e, args, ctx):
    v = _all_numbers(e, args, ctx)
    return min(v) if v else 0.0


def f_average(e, args, ctx):
    v = _all_numbers(e, args, ctx)
    if not v:
        raise _Raise(DIV0)
    return sum(v) / len(v)


def f_count(e, args, ctx):
    n = 0
    for a in args:
        v = e.ev(a, ctx)
        if isinstance(v, Range):
            n += sum(1 for x in e.arrays(v)[3].tolist() if _is_num(x))
        elif _is_num(v):
            n += 1
    return float(n)


def f_var(e, args, ctx):
    v = _all_numbers(e, args, ctx)
    if len(v) < 2:
        raise _Raise(DIV0)
    m = sum(v) / len(v)
    return sum((x - m) ** 2 for x in v) / (len(v) - 1)


def f_stdev(e, args, ctx):
    return math.sqrt(f_var(e, args, ctx))


def f_sqrt(e, args, ctx):
    x = _num(e.arg(args[0], ctx))
    if x < 0:
        raise _Raise(NUM)
    return math.sqrt(x)


def f_abs(e, args, ctx):
    return abs(_num(e.arg(args[0], ctx)))


def f_int(e, args, ctx):
    return float(math.floor(_num(e.arg(args[0], ctx))))


def f_round(e, args, ctx):
    x = _num(e.arg(args[0], ctx))
    d = int(_num(e.arg(args[1], ctx))) if len(args) > 1 else 0
    return xl_round(x, d)


def f_fixed(e, args, ctx):
    """FIXED(number, decimals=2, no_commas=FALSE): rounded text with thousands separators."""
    x = _num(e.arg(args[0], ctx))
    d = int(_num(e.arg(args[1], ctx))) if len(args) > 1 and args[1][0] != "blank" else 2
    no_commas = bool(_num(e.arg(args[2], ctx))) if len(args) > 2 and args[2][0] != "blank" else False
    x = xl_round(x, d)
    s = f"{abs(x):.{max(d, 0)}f}" if not no_commas else f"{abs(x):.{max(d, 0)}f}"
    if not no_commas:
        whole, _, frac = s.partition(".")
        whole = f"{int(whole):,}"
        s = whole + ("." + frac if frac else "")
    return ("-" if x < 0 else "") + s


def f_concatenate(e, args, ctx):
    return "".join(text(e.arg(a, ctx)) if a[0] != "blank" else "" for a in args)


def f_left(e, args, ctx):
    s = text(e.arg(args[0], ctx))
    n = int(_num(e.arg(args[1], ctx))) if len(args) > 1 else 1
    return s[:n]


def f_right(e, args, ctx):
    s = text(e.arg(args[0], ctx))
    n = int(_num(e.arg(args[1], ctx))) if len(args) > 1 else 1
    return s[-n:] if n else ""


def f_value(e, args, ctx):
    return _num(e.arg(args[0], ctx))


FUNCTIONS = {
    "IF": f_if, "IFERROR": f_iferror, "ISERROR": f_iserror, "AND": f_and, "OR": f_or, "NOT": f_not,
    "COUNTIFS": f_countifs, "COUNTIF": f_countif, "SUMIFS": f_sumifs, "SUMIF": f_sumif, "AVERAGEIFS": f_averageifs,
    "SUM": f_sum, "MAX": f_max, "MIN": f_min, "AVERAGE": f_average, "COUNT": f_count, "VAR": f_var,
    "STDEV": f_stdev, "SQRT": f_sqrt, "ABS": f_abs, "INT": f_int, "ROUND": f_round, "FIXED": f_fixed,
    "CONCATENATE": f_concatenate, "CONCAT": f_concatenate, "LEFT": f_left, "RIGHT": f_right, "VALUE": f_value,
}


@lru_cache(maxsize=None)
def col_index(letters: str) -> int:
    return column_index_from_string(letters)
