"""6.4 T-test sheets laid out box by box as the T-test workbooks of test-data/04_estimate/T-test and Confidential
(no tkinter): comb('c) / comb('S) of "1 Central.xlsx" / "2 State.xlsx" (single-fold) and "01 Central.xlsx" /
"02 State.xlsx" (double-fold), pool(p) of the State workbooks. Columns A–M with the sheets' widths; the rows the
single-fold sheets hide (title, varieties, area, combined yield / variance, S.E.) are hidden here too.
The screen (ui.form_grid.FormSheet) and the Excel sheets T-test Central / State / Pooled show the same Form.
"""
from __future__ import annotations

from krishi_soft.core.cells import Cell, Form, Placed

# widths of the sheets (B, D and J, K a little wider: state names in English, t values and N.A. in Calibri)
COMB_WIDTHS = [8.43, 11.0, 8.43, 8.4, 7.7, 3.0, 6.4, 3.6, 8.43, 6.5, 4.5, 5.0, 14.7]
POOL_WIDTHS = [8.43, 11.0, 8.43, 8.4, 8.43, 2.6, 8.43, 3.7, 2.9, 8.43, 8.43, 8.43, 14.7]
TITLE = 'INTERMEDIATE TABLE "4"'
NOTE = "NOTE: N.A. means data is not available"
SINGLE_HIDDEN = (0, 1, 2, 3, 6, 7, 8, 9, 14, 15) + tuple(range(23, 36))   # rows 1-4, 7-10, 15-16, 24-36


class _Boxes:
    def __init__(self):
        self.boxes: list[Placed] = []

    def put(self, r: int, c: int, span: int, text, kind: str = "plain", rows: int = 1, anchor: str = "center",
            style: dict | None = None) -> None:
        self.boxes.append(Placed(r, c, Cell("" if text is None else str(text), span=span, kind=kind, anchor=anchor,
                                            style=style), rows))


SMALL = {"size": -2}
BIG = {"size": 2, "bold": True}


def _header(b: _Boxes, h: dict, boxed: bool) -> None:
    """Rows 5-6: State, Year, Crop / Season, Prepared by (pink boxes on comb sheets, plain on pool)."""
    lab, val = ("head", "pink") if boxed else ("plain", "plain")
    bold = {"bold": True}
    b.put(4, 0, 1, "State", lab, anchor="w"), b.put(4, 1, 1, h["state"], val, anchor="w", style=bold)
    b.put(4, 2, 1, "Year", lab, anchor="e"), b.put(4, 3, 1, h["year"], val, anchor="w", style=bold)
    b.put(4, 4, 1, "Crop", lab, anchor="e"), b.put(4, 5, 2, h["crop"], val, anchor="w", style=bold)
    b.put(5, 0, 1, "Season", lab, anchor="w"), b.put(5, 1, 1, h["season"], val, anchor="w", style=bold)
    b.put(5, 2, 2, "Prepared by:", lab, anchor="e"), b.put(5, 4, 3, h["prepared_by"], val, anchor="w", style=bold)


def _t_rows(b: _Boxes, r: int, left: str, right: str, t: dict, show) -> None:
    """One T-test line (two rows): Current vs Previous = √ (Y1 - Y2) / (V1 + V2) = ± t  <  1.96  Insignificant."""
    for c, text in ((0, left), (1, "vs"), (2, right), (3, "=   √"), (7, "="), (8, "±")):
        b.put(r, c, 1, text, rows=2)
    b.put(r, 4, 1, show(t["y1"]), "over"), b.put(r, 5, 1, "-", "over"), b.put(r, 6, 1, show(t["y2"]), "over")
    b.put(r + 1, 4, 1, show(t["v1"])), b.put(r + 1, 5, 1, "+"), b.put(r + 1, 6, 1, show(t["v2"]))
    b.put(r, 9, 1, show(t["t"]), rows=2, anchor="w")
    b.put(r, 10, 1, t["sign"], rows=2), b.put(r, 11, 1, "1.96", rows=2)
    b.put(r, 12, 1, t["result"], "result", rows=2)


def _fraction(b: _Boxes, r: int, label: str, top: str, bottom: str, value: str, unit: str = "",
              big: bool = False) -> None:
    """Combined Yield Yc =  (Y1 x A1) + (Y2 x A2) / (A1 + A2)      value Kg/hac."""
    b.put(r, 0, 2, label, rows=2, anchor="w")
    b.put(r, 2, 3, top, "over", rows=2)
    b.put(r + 2, 2, 2, bottom)
    b.put(r + 1, 5, 2, value, "result" if big else "plain", rows=2)
    if unit:
        b.put(r + 1, 7, 3, unit, "result", rows=2, anchor="w")


def _se_rows(b: _Boxes, r: int, se: str, pct: str) -> None:
    b.put(r, 0, 1, "SE = √", anchor="e"), b.put(r, 1, 2, "Variance", style={"border": "top"}, anchor="w")
    b.put(r, 5, 2, se)
    b.put(r + 2, 0, 1, "% SE =", rows=2, anchor="w")
    b.put(r + 2, 1, 1, "S.E.", "over"), b.put(r + 3, 1, 1, "Yield")
    b.put(r + 2, 2, 1, "x 100", rows=2, anchor="w")
    b.put(r + 2, 5, 2, pct, "result", rows=2)


def comb_form(d: dict, show) -> Form:
    """comb('c) / comb('S): d = header, sample ('Central' / 'State'), fold, parts [(name, Y, V, A)], ces
    (yield, pct, year, var), planned, analysed, prev (yield, var), prev_pooled (yield, var) for State, the combined
    yield, variance, se, pct and the tests prev / ces."""
    b = _Boxes()
    single = d["fold"] == "single"
    who = d["sample"]
    b.put(0, 0, 13, TITLE, "heading", rows=2)
    b.put(2, 0, 13, "Preparation of estimates based on Combined Sample", "subtitle", rows=2)
    _header(b, d["header"], True)
    b.put(6, 0, 7, "Combined Sample" if single else f"Combined Sample ({who})", "heading", rows=2,
          style={"border": "box"})
    parts = d["parts"]
    o = 0                                                     # rows added for more than two varieties
    if single:
        name, y, v, a = parts[0]
        b.put(8, 0, 3, name, "bold", rows=2)
        b.put(10, 0, 2, f"Yield {who.lower()}", "head", rows=2), b.put(10, 2, 1, show(y), "pink", rows=2)
        b.put(12, 0, 2, f"Variance {who.lower()}", "head", rows=2), b.put(12, 2, 1, show(v), "pink", rows=2)
        b.put(14, 0, 2, "Area (A1)", "head", rows=2), b.put(14, 2, 1, show(a), "pink", rows=2)
    else:
        for k in range(0, len(parts), 2):
            r0 = 8 + 4 * k
            for j, (name, y, v, a) in enumerate(parts[k:k + 2]):
                i = k + j + 1
                lc, ls, vc, vs = (0, 2, 2, 1) if j == 0 else (3, 2, 5, 2)
                b.put(r0, lc, 3 if j == 0 else 4, name, "bold", rows=2, style={"size": 2})
                for dr, label, val in ((2, f"Yield Rate (Y{i})", y), (4, f"Variance (V{i})", v), (6, f"Area (A{i})", a)):
                    b.put(r0 + dr, lc, ls, label, "head", rows=2)
                    b.put(r0 + dr, vc, vs, show(val), "pink", rows=2)
        o = 8 * ((len(parts) + 1) // 2 - 1)
    ces = d["ces"]
    b.put(16 + o, 0, 7, "data for confidential sheet", "head")
    b.put(17 + o, 0, 2, "CES YIELD", "head"), b.put(17 + o, 2, 2, show(ces["yield"]), "pink")
    b.put(17 + o, 4, 3, f"PLANNED {who.upper()}", "head", style=SMALL), b.put(17 + o, 7, 2, show(d["planned"]), "pink")
    b.put(18 + o, 0, 2, "CES %SE", "head"), b.put(18 + o, 2, 2, show(ces["pct"]), "pink")
    b.put(18 + o, 4, 3, f"ANALYSED {who.upper()}", "head", style=SMALL), b.put(18 + o, 7, 2, show(d["analysed"]), "pink")
    b.put(19 + o, 0, 2, "CES REF YEAR", "head"), b.put(19 + o, 2, 2, show(ces["year"]), "pink")
    state = who == "State"
    b.put(20 + o, 0, 9 if state else 4, "FOR T TEST", "head")
    tag = "C" if who == "Central" else "S"
    b.put(21 + o, 0, 2, f"Pre Yield('{tag})", "head"), b.put(21 + o, 2, 2, show(d["prev"][0]), "pink")
    b.put(22 + o, 0, 2, f"Pre Variance('{tag})", "head"), b.put(22 + o, 2, 2, show(d["prev"][1]), "pink")
    if state:
        b.put(21 + o, 4, 3, "pre yield pooled", "head"), b.put(21 + o, 7, 2, show(d["prev_pooled"][0]), "pink")
        b.put(22 + o, 4, 3, "pre variance pooled", "head"), b.put(22 + o, 7, 2, show(d["prev_pooled"][1]), "pink")
    n = max(2, len(parts))
    terms = lambda fmt: " + ".join(fmt.format(i=i) for i in range(1, n + 1))
    sym = "Yc" if who == "Central" else "Yp"
    _fraction(b, 23 + o, f"Combined Yield {sym} =", terms("(Y{i} x A{i})") + ".", f"({terms('A{i}')})",
              show(d["yield"]), "Kg/hac.", big=True)
    _fraction(b, 28 + o, f"Combined Variance {sym.replace('Y', 'V')} =", terms("A{i}²xV{i}") + " .",
              f"({terms('A{i}')})²", show(d["variance"]))
    _se_rows(b, 32 + o, show(d["se"]), show(d["pct"]))
    b.put(37 + o, 0, 13, "T - test", "heading")
    _t_rows(b, 38 + o, "Current", "Previous", d["tests"]["prev"], show)
    _t_rows(b, 41 + o, "Current", "CES", d["tests"]["ces"], show)
    b.put(43 + o, 7, 6, NOTE, style={"bold": True})
    heights = {4: 17, 5: 15, 37 + o: 15.6, 40 + o: 15.6}
    hidden = SINGLE_HIDDEN if single else ()
    return Form(cols=13, rows=45 + o, boxes=b.boxes, widths=COMB_WIDTHS, heights=heights, default_height=12.75,
                hidden_rows=hidden, indent=0)


def pool_form(d: dict, show) -> Form:
    """pool(p): d = header, central (yield, var), state (yield, var), pooled yield, variance, se, pct, tests prev /
    ces / cs."""
    b = _Boxes()
    b.put(0, 0, 7, TITLE, "heading", rows=2)
    b.put(2, 0, 7, "Preparation of estimates based on Pooled Sample", "subtitle", rows=2)
    _header(b, d["header"], False)
    b.put(6, 0, 7, "Pooled Sample", "heading", rows=2, style={"border": "box"})
    b.put(8, 0, 3, "Central", "bold", rows=2, style={"size": 2}), b.put(8, 3, 4, "State", "bold", rows=2,
                                                                     style={"size": 2})
    (cy, cv), (sy, sv) = d["central"], d["state"]
    b.put(10, 0, 2, "Yield Rate (Y1)", "head", rows=2), b.put(10, 2, 1, show(cy), "value", rows=2, anchor="e")
    b.put(10, 3, 2, "Yield Rate (Y2)", "head", rows=2), b.put(10, 5, 2, show(sy), "value", rows=2)
    b.put(12, 0, 2, "Variance (V1)", "head", rows=2), b.put(12, 2, 1, show(cv), "value", rows=2, anchor="e")
    b.put(12, 3, 2, "Variance (V2)", "head", rows=2), b.put(12, 5, 2, show(sv), "value", rows=2)
    _fraction(b, 14, "Pooled Yield Yp =", "(Y1 x V2) + (Y2 x V1).", "(V1+ V2)", show(d["yield"]), "Kg/hac.",
              big=True)
    _fraction(b, 18, "Pooled Variance Vp =", "(V1 x V2) .", "(V1+ V2)", show(d["variance"]))
    _se_rows(b, 22, show(d["se"]), show(d["pct"]))
    b.put(27, 0, 13, "T - test", "heading")
    _t_rows(b, 28, "Current Pooled", "Previous Pooled", d["tests"]["prev"], show)
    _t_rows(b, 31, "Pooled", "CES", d["tests"]["ces"], show)
    _t_rows(b, 34, "Central", "State", d["tests"]["cs"], show)
    b.put(36, 7, 6, NOTE)
    return Form(cols=13, rows=38, boxes=b.boxes, widths=POOL_WIDTHS, heights={27: 24, 30: 15.6, 33: 15.6},
                default_height=12.75, indent=0)
