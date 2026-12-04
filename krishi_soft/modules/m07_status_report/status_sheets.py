"""The big row-by-row helper sheets of the report workbooks, computed natively (README Module 8.2, §8 F35).

In Excel each of these sheets is thousands of copies of one formula per column; evaluating them cell by cell would
take minutes, so they are computed here with numpy, column by column, following the reference formula of the
column (kept in the model: heading rows + first data row):

  Basicdata  ='[1]RC-7'!A2 ...  the RC-7 rows (rows 2-5001, a blank cell reads 0), BI = CONFAC x QTYP / 10000,
             BJ / BK = yield!B / yield!C
  yield      A = yield (kg/ha), B 'e0' = 1 when no E-code is 1 or 9 (STAGIN <> 0), C 'e16' = 1 when an E-code is 9
  villages   1 when the district / village of the row has an experiment of the column's sample, season, crop,
             STAGIN <> 3
  Stdev      the yield of the row for the column's sample, season, crop, STAGIN = 1 and IRR = 1 (irrigated) / 0,
             else ""; row r reads Basicdata row r-1
  %se        the yield for the column's sample, season, crop, STAGIN = 1, else ""
  cal        (TY-series) the Basicdata row + BI = CONFAC x QTYP / 10000 (0 when either is 0),
             BJ = 0 when FERTC or MANUR is 1 (else 1), BK = the opposite
  BD CY / PY (TAnnex) the RC-7 rows
The sample, the season cell (Crops!B5 = season 1, D5 = season 2) and IRR are read from each column's formula; the
crop is the column's heading (row 1, a formula on Crops).
"""
from __future__ import annotations

import re

import numpy as np

from krishi_soft.core import xlcalc
from krishi_soft.core.xlcalc import ArraySheet, Engine, FormulaSheet, Sheet

ROWS = 5001                                         # Basicdata rows 2..5001 (formulas read rows 2..5000)
E_CODES = ["S", "T", "U", "V", "W", "X", "AB", "AG", "AL", "AN", "AR", "BB", "BC", "AI", "AZ"]
_LINK = re.compile(r"^='?\[(\d+)\]([^'!]+)'?!A1$")
_SAMPLE = re.compile(r"Basicdata!\$?B\$?\d+(?::\$?B\$?\d+,|=)(\d)")
_SEASON = re.compile(r"Crops!(\$?[A-Z]+\$?\d+)")
_IRR = re.compile(r"Basicdata!\$?AM\$?\d+=(\d)")


def col(letters: str) -> int:
    return xlcalc.col_index(letters)


def _coord(text: str) -> tuple[int, int]:
    m = re.match(r"\$?([A-Z]+)\$?(\d+)", text)
    return int(m.group(2)), col(m.group(1))


def _cells(raw: dict[str, object]) -> dict[tuple[int, int], object]:
    return {_coord(k): v for k, v in raw.items()}


class NativeSheet(Sheet):
    """Computed on first use; `raw` = the model's heading rows / first data row of the sheet."""

    def __init__(self, book: str, name: str, raw: dict[str, object]):
        self.book, self.name = book, name
        self.raw = _cells(raw)
        self.heads = FormulaSheet(book, name, {k: v for k, v in self.raw.items() if k[0] <= self.head_rows})
        last = max((r for r, _ in self.raw), default=0)            # the totals row under the data, if any
        self.foot = FormulaSheet(book, name, {k: v for k, v in self.raw.items()
                                              if k[0] == last and last > self.head_rows + 2 and k[1] > 2
                                              and isinstance(v, str) and v.startswith("=")})
        self.arr: ArraySheet | None = None

    head_rows = 1

    def _build(self, engine: Engine) -> dict[int, np.ndarray]:
        raise NotImplementedError

    def _ensure(self, engine: Engine) -> ArraySheet:
        if self.arr is None:
            self.cols = self._build(engine)                            # numeric columns (row index = Excel row)
            shown = dict(self.cols)
            self.arr = ArraySheet(shown)                               # set first: headings may read other sheets
            for (r, c), _ in self.heads.cells.items():                 # heading rows as Excel shows them
                a = shown.get(c)
                a = np.full(ROWS + 1, None, dtype=object) if a is None else a.astype(object)
                shown[c] = a
            for (r, c), _ in self.heads.cells.items():
                shown[c][r] = self.heads.get(r, c, engine)
        return self.arr

    def get(self, r, c, engine):
        arr = self._ensure(engine)
        if (r, c) in self.foot.cells:
            return self.foot.get(r, c, engine)
        return arr.get(r, c, engine)

    def block(self, r1, c1, r2, c2, engine):
        return self._ensure(engine).block(r1, c1, r2, c2, engine)

    # helpers
    def first(self, c: int) -> str:
        """The column's formula in its first data row."""
        r = self.head_rows + 1
        v = self.raw.get((r, c))
        return v if isinstance(v, str) else ""

    def data_cols(self) -> list[int]:
        r = self.head_rows + 1
        return sorted(c for (rr, c), v in self.raw.items() if rr == r and isinstance(v, str) and v.startswith("="))

    def basic(self, engine: Engine) -> "Basicdata":
        s = engine.books[self.book].sheets["Basicdata"]
        s._ensure(engine)
        return s


def _numbers(values) -> np.ndarray:
    out = np.zeros(len(values))
    for i, v in enumerate(values):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[i] = float(v)
        elif isinstance(v, str):
            try:
                out[i] = float(v)
            except ValueError:
                out[i] = 0.0
    return out


class Basicdata(NativeSheet):
    """='[n]RC-7'!A1 ... copied over the source rows; blank -> 0 (a link to an empty cell)."""

    def _source(self, engine: Engine):
        m = _LINK.match(str(self.raw.get((1, 1), "")))
        if not m:
            raise ValueError(f"{self.book}!{self.name}: A1 is not a link to the RC-7 sheet")
        book = engine.books[self.book].links.get(m.group(1))
        return engine.sheet(book, m.group(2))

    def _build(self, engine):
        src = self._source(engine)
        cols = {}
        for c in range(1, 60):                                           # A .. BG: the 59 RC-7 columns
            vals = src.block(1, c, ROWS, c, engine)[:, 0] if src is not None else np.full(ROWS, None, dtype=object)
            cols[c] = np.concatenate([[0.0], _numbers(vals)])
        self.cols = cols
        if (2, col("BI")) in self.raw:                                   # RC-7 Tables books: yield columns
            cols[col("BI")] = cols[col("H")] * cols[col("AA")] / 10000
            y = yield_columns(cols)
            cols[col("BJ")], cols[col("BK")] = y["e0"], y["e16"]
        return cols

    def column(self, letters: str) -> np.ndarray:
        return self.cols[col(letters)]


def yield_columns(cols: dict[int, np.ndarray]) -> dict[str, np.ndarray]:
    rc, stagin = cols[col("A")], cols[col("N")]
    codes = np.stack([cols[col(x)] for x in E_CODES])
    any_19 = ((codes == 1) | (codes == 9)).any(axis=0)
    any_9 = (codes == 9).any(axis=0)
    e0 = np.where((rc == 0) | (stagin == 0), 0.0, np.where(any_19, 0.0, 1.0))
    e16 = np.where(rc == 0, 0.0, np.where(any_9, 1.0, 0.0))
    return {"e0": e0, "e16": e16}


class YieldSheet(NativeSheet):
    def _build(self, engine):
        b = self.basic(engine)
        y = yield_columns(b.cols)
        return {1: b.column("H") * b.column("AA") / 10000, 2: y["e0"], 3: y["e16"]}


class _ByCrop(NativeSheet):
    """Columns of one sample / season / crop (heading = crop code)."""

    def params(self, engine: Engine, c: int):
        f = self.first(c)
        s = _SAMPLE.search(f)
        z = _SEASON.search(f)
        if not s or not z:
            return None
        sr, sc = _coord(z.group(1))
        season = engine.value(self.book, "Crops", sr, sc)
        crop = self.heads.get(1, c, engine)
        irr = _IRR.search(f)
        return (int(s.group(1)), xlcalc._num(season) if season is not None else 0.0,
                xlcalc._num(crop) if crop not in (None, "") else 0.0, int(irr.group(1)) if irr else None)


class VillagesSheet(_ByCrop):
    def _build(self, engine):
        b = self.basic(engine)
        rows = sorted(r for (r, c) in self.raw if c == 1 and r >= 2)
        ab = FormulaSheet(self.book, self.name, {k: v for k, v in self.raw.items() if k[1] <= 2 and k[0] >= 2})
        own = Engine({self.book: xlcalc.Book(self.book, {self.name: ab})})     # the list is '=A2+1' ... on itself
        dist = np.array([xlcalc._num(ab.get(r, 1, own)) for r in rows])
        vill = np.array([xlcalc._num(ab.get(r, 2, own)) for r in rows])
        cols = {1: np.full(ROWS + 1, None, dtype=object), 2: np.full(ROWS + 1, None, dtype=object)}
        for r, d, v in zip(rows, dist, vill):
            cols[1][r], cols[2][r] = d, v
        B, D, E, N, J, K = (b.column(x)[1:] for x in ("B", "D", "E", "N", "J", "K"))
        for c in self.data_cols():
            p = self.params(engine, c)
            if p is None:
                continue
            sample, season, crop, _ = p
            sel = (B == sample) & (D == season) & (E == crop) & (N != 3)
            have = set(zip(J[sel].tolist(), K[sel].tolist()))
            a = np.full(ROWS + 1, None, dtype=object)
            for r, d, v in zip(rows, dist.tolist(), vill.tolist()):
                a[r] = 1.0 if (d, v) in have else 0.0
            cols[c] = a
        return cols


class _YieldBy(_ByCrop):
    offset = 0                                       # Stdev row r reads Basicdata row r - 1

    def _build(self, engine):
        b = self.basic(engine)
        B, D, E, N, AM, BI = (b.column(x) for x in ("B", "D", "E", "N", "AM", "BI"))
        cols = {}
        start = self.head_rows + 1
        for c in self.data_cols():
            p = self.params(engine, c)
            if p is None:
                continue
            sample, season, crop, irr = p
            sel = (B == sample) & (D == season) & (E == crop) & (N == 1)
            if irr is not None:
                sel &= AM == irr
            a = np.full(ROWS + 1, None, dtype=object)
            src_rows = np.arange(start - self.offset, ROWS + 1)
            dst_rows = src_rows + self.offset
            keep = dst_rows <= ROWS
            src_rows, dst_rows = src_rows[keep], dst_rows[keep]
            vals = BI[src_rows].astype(object)
            vals[~sel[src_rows]] = ""
            a[dst_rows] = vals
            cols[c] = a
        return cols


class StdevSheet(_YieldBy):
    head_rows = 2
    offset = 1


class PctSeSheet(_YieldBy):
    head_rows = 1
    offset = 0


class CalSheet(NativeSheet):
    """TY-series cal: Basicdata copied (headings too) + BI / BJ / BK."""

    def _build(self, engine):
        b = self.basic(engine)
        cols = {c: a.copy() for c, a in b.cols.items() if c <= 59}
        H, AA, AQ, AY = (b.column(x) for x in ("H", "AA", "AQ", "AY"))
        cols[col("BI")] = np.where((H == 0) | (AA == 0), 0.0, H * AA / 10000)
        fert = (AQ == 1) | (AY == 1)
        cols[col("BJ")] = np.where(fert, 0.0, 1.0)
        cols[col("BK")] = np.where(fert, 1.0, 0.0)
        heads = b.heads
        for c in range(1, 60):
            cols[c] = cols[c].astype(object)
            cols[c][1] = heads.get(1, c, engine)
        return cols

    def _ensure(self, engine):
        if self.arr is None:
            cols = self._build(engine)
            for (r, c), v in self.raw.items():                     # labels of BI1..BK1
                if r == 1 and c > 59 and not (isinstance(v, str) and v.startswith("=")):
                    cols.setdefault(c, np.full(ROWS + 1, None, dtype=object))
                    cols[c] = cols[c].astype(object)
                    cols[c][1] = v
            self.arr = ArraySheet(cols)
        return self.arr


class CopySheet(NativeSheet):
    """BD CY / BD PY of TAnnex: the RC-7 rows (a link per cell)."""

    def _build(self, engine):
        m = _LINK.match(str(self.raw.get((1, 1), "")))
        book = engine.books[self.book].links.get(m.group(1)) if m else None
        src = engine.sheet(book, m.group(2)) if m else None
        cols = {}
        for c in range(1, 60):
            vals = src.block(1, c, ROWS, c, engine)[:, 0] if src is not None else np.full(ROWS, None, dtype=object)
            cols[c] = np.concatenate([[0.0], _numbers(vals)])
        return cols


NATIVE = {"Basicdata": Basicdata, "yield": YieldSheet, "villages": VillagesSheet, "Stdev": StdevSheet,
          "%se": PctSeSheet, "cal": CalSheet, "BD CY": CopySheet, "BD PY": CopySheet}


def native_sheet(book: str, name: str, raw: dict[str, object]) -> NativeSheet:
    return NATIVE[name](book, name, raw)
