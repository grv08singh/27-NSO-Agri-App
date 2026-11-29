"""Cotton workbook (no tkinter): the computed CottonRun written into resources/cotton_estimate_template.xlsx — the
layout, fonts, font sizes, number formats, borders, fills and print set-up of KH_4_Picking_Cotton_Estimate.xlsx —
saved as <Crop_cd>_<Season Name>_<Crop_Nm>.xlsx with the sheets Confidential, T-test, Information Accompanying,
Calculations, Prev_year_details, BD-Cotton_B, BD-Cotton_A (the screen's tabs in reverse order). The screen draws
every tab from the same sheets (core.sheet_form), so what is shown is what is saved.
"""
from __future__ import annotations

import os
import tempfile
from copy import copy
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Border, Font, Side
from openpyxl.utils import get_column_letter

from krishi_soft.core import paths
from krishi_soft.core.codes import clean
from krishi_soft.core.sheet_form import form_from_sheet, theme_colours
from krishi_soft.modules.m07_estimates import cotton as ct
from krishi_soft.modules.m07_estimates import info
from krishi_soft.modules.m07_estimates.ttest import xround

BD_A, BD_B, PREV, CALC, IA, TTEST, CONF = ("BD-Cotton_A", "BD-Cotton_B", "Prev_year_details", "Calculations",
                                           "Information Accompanying", "T-test", "Confidential")
TABS = [BD_A, BD_B, PREV, CALC, IA, TTEST, CONF]              # on screen; saved in the reverse order
SAVED_ORDER = list(reversed(TABS))
THIN = Side(style="thin", color="000000")
T_WIDTHS = {"E": 7.5, "G": 7.5}                   # T-test: room for the variances (README §8 E17)


def _num(v):
    """A number as the sheet stores it ('' / None stay empty; text that is a number becomes the number)."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v) if float(v).is_integer() else v
    s = clean(v)
    if s == "":
        return None
    try:
        f = float(s)
        return int(f) if f.is_integer() and "." not in s else f
    except ValueError:
        return s


def _set(ws, coord: str, value, text: bool = False) -> None:
    c = ws[coord]
    c.value = (None if value in (None, "") else str(value)) if text else _num(value)
    if isinstance(c.value, str) and c.value.startswith("="):
        c.data_type = "s"                            # a label such as "=  √", not a formula


def _copy_row_style(ws, src: int, dst: int, cols: int) -> None:
    for c in range(1, cols + 1):
        s, d = ws.cell(row=src, column=c), ws.cell(row=dst, column=c)
        if s.has_style:
            d._style = copy(s._style)
    ws.row_dimensions[dst].height = 15


# ---------------------------------------------------------------- sheets
def _bd(ws, pl: list, group: str, picking: int, head: dict) -> None:
    ncols = 15 if group == "A" else 13
    _set(ws, "A2", f"State: {head['state']}", True)
    _set(ws, "A3", f"Crop: {head['crop']}", True)
    if group == "A":
        _set(ws, "E2", head["year"], True), _set(ws, "H2", ct.SAMPLE, True), _set(ws, "H3", head["season"], True)
        _set(ws, "E4", f"Gross {picking}\n(picking)", True), _set(ws, "G4", f"Net {picking}\n(picking)", True)
    else:
        _set(ws, "C2", head["year"], True), _set(ws, "F2", ct.SAMPLE, True), _set(ws, "F3", head["season"], True)
    rows = [p for p in pl if p.group == group]
    for i, p in enumerate(rows):
        r = 5 + i
        if r > 6:
            _copy_row_style(ws, 5 if p.expt == "I" else 6, r, ncols)
        flag = lambda k: (1 if clean(p.flags.get(k, "")) == "1" else 0) if p.flags else None
        code = lambda k: _num(p.flags.get(k, "")) if p.flags else None
        weights = (p.x, p.y) if group == "A" else (p.x,)
        shown = [w if p.weighed else p.status for w in weights]
        _set(ws, f"A{r}", p.district_name, True), _set(ws, f"B{r}", p.os, True), _set(ws, f"C{r}", p.expt, True)
        if group == "A":
            vals = shown + shown + [flag("HY"), flag("IRR"), flag("FERT"), flag("MANURE"), flag("PEST"),
                                    code("COND"), code("AFF")]
            cols = "EFGHIJKLMNO"
        else:
            vals = shown + shown + [flag("HY"), flag("IRR"), flag("FERT"), flag("MANURE"), flag("PEST"),
                                    code("COND"), code("AFF")]
            cols = "EFGHIJKLM"
        for col, v in zip(cols, vals):
            _set(ws, f"{col}{r}", v)
    last = max(6, 4 + len(rows))
    for r in range(5 + len(rows), 7):                # fewer plots than the template's two style rows
        for c in range(1, ncols + 1):
            ws.cell(row=r, column=c).value = None
    ws.print_area = f"A1:{get_column_letter(ncols)}{last}"
    ws.row_breaks.brk = []


def _prev(ws, run) -> None:
    v = run.values
    for coord, val in (("E2", ct.SAMPLE), ("E3", run.state), ("E4", run.season_name), ("E5", run.crop_nm),
                       ("E9", run.year), ("E19", run.counts["PLANNED"]), ("E20", run.counts["ANALYSED"])):
        _set(ws, coord, val, isinstance(val, str))
    for key, coord in ct.PREV_CELLS.items():
        text = key.startswith(("YE", "PREPARED", "CES_YEAR"))
        _set(ws, coord, v.get(key, ""), text)
    for coord, label, like in (("I35", "20000-25000", "H35"), ("J35", "above 25000", "H35"), ("J36", None, "H36")):
        if label:
            ws[coord].value = label
        ws[coord]._style = copy(ws[like]._style)


def _calc(ws, run) -> None:
    C = run.calc
    head = {"A2": f"State: {run.state}", "B2": f"Sample: {ct.SAMPLE}", "C2": f"Year: {run.year}",
            "A3": f"Season: {run.season_name}", "B3": f"Crop: {run.crop_nm}", "B4": "Prepared by:",
            "C4": run.values.get("PREPARED_BY", "")}
    for coord, val in head.items():
        _set(ws, coord, val, True)
    for coord, val in C.items():
        _set(ws, coord, val)
    _set(ws, "B9", f"Sum of {'two' if run.picking == 2 else 'four'} picking", True)


def _pct(n, d, places=0):
    return None if n is None or not d else xround(n * 100 / d, places)


def _fixed(n, d):
    return "" if n is None or not d else f"{xround(n * 100 / d):,.0f}"


def _ia(ws, run) -> None:
    v, c = run.values, run.counts
    f = ct._f
    _set(ws, "M3", run.year, True), _set(ws, "B5", run.state, True), _set(ws, "G5", run.crop_nm, True)
    _set(ws, "M5", run.season_name, True)
    _set(ws, "A7", "Details on yield rate (Lint/hac) :", True)
    _set(ws, "A8", "Year", True), _set(ws, "E8", "(i) ICS Yield (with SE%)", True)
    _set(ws, "J8", "(ii) CES Yield (with SE%)", True)
    pair = lambda y, s: "" if not (clean(y) or clean(s)) else f"{clean(y)} ({clean(s)})"
    for i, r in enumerate(range(9, 14), start=1):
        _set(ws, f"A{r}", v.get(f"YE{i}", ""), True)
        _set(ws, f"E{r}", pair(v.get(f"IY{i}"), v.get(f"IS{i}")), True)
        _set(ws, f"J{r}", pair(v.get(f"CY{i}"), v.get(f"CS{i}")), True)
    # receipt
    cur = [c["ANALYSED"], c["MISSED"], c["LOST"], c["REJECTED"], c["NR"]]
    for col, val in zip("CFHKM", cur):
        _set(ws, f"{col}18", val)
    _set(ws, "B18", c["PLANNED"]), _set(ws, "D18", _pct(c["ANALYSED"], c["PLANNED"]))
    prev = {k: f(v.get(f"P:{k}")) for k in ct.PREV_COUNTS}
    pr = [prev["ANALYSED"], prev["MISSED"], prev["LOST"], prev["REJECTED"], prev["NR"]]
    for col, val in zip("CFHKM", pr):
        _set(ws, f"{col}19", val)
    p_planned = sum(x or 0 for x in pr) if any(x is not None for x in pr) else None
    p_an = prev["ANALYSED"]
    _set(ws, "B19", p_planned), _set(ws, "D19", _pct(p_an, p_planned))
    # yield classes
    bins = [b[0] for b in info.BINS]
    cols = "BCDFHKM"
    cum = 0
    for col, b in zip(cols, bins):
        n = c[b]
        cum += n
        _set(ws, f"{col}22", n), _set(ws, f"{col}23", cum)
        _set(ws, f"{col}24", _fixed(n, c["ANALYSED"]), True), _set(ws, f"{col}25", _fixed(cum, c["ANALYSED"]), True)
    run_sum = None
    for k, (col, b) in enumerate(zip(cols, bins)):
        n = prev[b]
        _set(ws, f"{col}26", n)
        if k == 0:
            pct = None if n is None or not p_an else min(100, xround(n * 100 / p_an))
            _set(ws, f"{col}27", pct)
            val = pct
        else:
            txt = _fixed(n, p_an)
            _set(ws, f"{col}27", txt, True)
            val = float(txt.replace(",", "")) if txt else None
        run_sum = None if val is None or (k and run_sum is None) else (run_sum or 0) + val
        _set(ws, f"{col}28", run_sum)
    # ancillary: C Irr, D HY, F Fertiliser, H Manure, K Pesticides, M total
    anc = [("C", "IRR"), ("D", "HY"), ("F", "FERT"), ("H", "MANURE"), ("K", "PEST")]
    for col, k in anc:
        _set(ws, f"{col}34", c[k]), _set(ws, f"{col}35", _pct(c[k], c["ANALYSED"]))
        _set(ws, f"{col}36", prev[k]), _set(ws, f"{col}37", _pct(prev[k], p_an))
    _set(ws, "M34", c["ANALYSED"]), _set(ws, "M36", p_an)
    for col, k in (("C", "GOOD"), ("E", "NORMAL"), ("H", "BELOW_NORMAL"), ("L", "DAMAGED")):
        _set(ws, f"{col}43", c[k]), _set(ws, f"{col}44", _pct(c[k], c["ANALYSED"]))
        _set(ws, f"{col}45", prev[k]), _set(ws, f"{col}46", _pct(prev[k], p_an))
    for col, k in (("B", "HEAVY_RAIN"), ("C", "FLOOD"), ("E", "DROUGHT"), ("H", "PESTS"), ("L", "OTHERS")):
        _set(ws, f"{col}52", c[k]), _set(ws, f"{col}54", prev[k])
    for k, coord in ct.DATES.items():
        _set(ws, coord, v.get(k, ""), True)


def _ttest(ws, run) -> None:
    v, e, t = run.values, run.estimate, run.tests
    for coord, val in (("C2", run.state), ("E2", run.year), ("H2", run.crop_nm), ("C3", run.season_name),
                       ("F3", v.get("PREPARED_BY", ""))):
        _set(ws, coord, val, True)
    _set(ws, "D6", e["yield"]), _set(ws, "D8", e["variance"]), _set(ws, "D10", e["pct_se"])
    _set(ws, "D13", v.get("CES_YIELD")), _set(ws, "D14", v.get("CES_SE")), _set(ws, "D15", v.get("CES_YEAR"), True)
    _set(ws, "K13", run.counts["PLANNED"]), _set(ws, "K14", run.counts["ANALYSED"])
    _set(ws, "D17", v.get("PRE_YIELD")), _set(ws, "D18", v.get("PRE_VAR"))
    for r, key in ((22, "prev"), (25, "ces")):
        x = t[key]
        _set(ws, f"D{r}", "=   √", True), _set(ws, f"H{r}", "=", True)
        ws[f"D{r}"].font = Font(name="Arial", size=ws[f"D{r}"].font.sz or 12)
        _set(ws, f"E{r}", e["yield"]), _set(ws, f"G{r}", x["y2"])
        _set(ws, f"E{r + 1}", e["variance"])
        _set(ws, f"G{r + 1}", ct.NA if key == "ces" and x["v2"] is None else
             (xround(x["v2"]) if key == "ces" and x["v2"] is not None else x["v2"]))
        _set(ws, f"J{r}", x["t"] if x["t"] is not None else ct.NA, x["t"] is None)
        _set(ws, f"K{r}", "" if x["t"] is None else x["sign"], True), _set(ws, f"M{r}", x["result"], True)
    _set(ws, "G27", "N.A. means data is not available", True)
    for col, width in T_WIDTHS.items():            # the sheet's 5.71 shows a 5-digit variance as ####
        ws.column_dimensions[col].width = max(ws.column_dimensions[col].width or 0, width)


def _conf(ws, run) -> None:
    v, e, t, c = run.values, run.estimate, run.tests, run.counts
    f = ct._f
    for coord, val in (("C5", run.state), ("K5", run.year), ("R5", run.season_name), ("W5", run.crop_nm),
                       ("L9", v.get("CES_YEAR", "")), ("D10", run.year), ("H10", run.previous_year),
                       ("D23", run.state),
                       ("E23", f"/ प्राक्क. / {run.crop_nm} / {run.year} / कृ.सां.")):
        _set(ws, coord, val, True)
    for coord, text, line in (("Q8", "(2) − (3)", True), ("Q9", "(3)", False), ("S8", "(2) − (4)", True),
                              ("S9", "(4)", False)):
        _set(ws, coord, text, True)
        if line:
            ws[coord].border = Border(bottom=THIN)
    y, py, pv, cy, cs = e["yield"], f(v.get("PRE_YIELD")), f(v.get("PRE_VAR")), f(v.get("CES_YIELD")), f(v.get("CES_SE"))
    has = y is not None
    pse = xround((pv ** 0.5) * 100 / py, 1) if has and py and pv is not None and pv >= 0 else None
    row = {"D17": y, "E17": "(" if has else "", "F17": e["pct_se"] if has else None, "G17": ")" if has else "",
           "H17": py if has else None, "I17": "(" if has and py is not None else "", "J17": pse,
           "K17": ")" if has and py is not None else "", "L17": cy if has else None, "M17": "(" if has else "",
           "N17": cs if has else None, "O17": ")" if has else "",
           "Q17": xround((y - py) * 100 / py, 1) if has and py else None,
           "R17": "*" if has and py and t["prev"]["result"] == "Significant" else "",
           "S17": xround((y - cy) * 100 / cy, 1) if has and cy else None,
           "T17": "*" if has and cy and t["ces"]["result"] == "Significant" else "",
           "U17": c["PLANNED"] if has else None, "V17": c["ANALYSED"] if has else None,
           "W17": xround(c["ANALYSED"] * 100 / c["PLANNED"]) if has and c["PLANNED"] else None}
    for coord, val in row.items():
        _set(ws, coord, val, isinstance(val, str))
    for key, coord in ct.REMARKS.items():
        r = int(coord[1:])
        if f"L{r}:W{r}" not in {str(m) for m in ws.merged_cells.ranges}:
            ws.merge_cells(f"L{r}:W{r}")
        for col in range(12, 24):
            ws.cell(row=r, column=col).border = Border(bottom=THIN)
        _set(ws, coord, v.get(key, ""), True)
        ws[coord].font = copy(ws[f"C{r}"].font)


# ---------------------------------------------------------------- workbook
def build(run):
    """The 7 sheets of the run, in memory (openpyxl Workbook)."""
    wb = load_workbook(paths.cotton_template_file())
    head = {"state": run.state, "crop": run.crop_nm, "year": run.year, "season": run.season_name}
    _bd(wb[BD_A], run.plots, "A", run.picking, head)
    _bd(wb[BD_B], run.plots, "B", run.picking, head)
    _prev(wb[PREV], run)
    _calc(wb[CALC], run)
    _ia(wb[IA], run)
    _ttest(wb[TTEST], run)
    _conf(wb[CONF], run)
    wb._sheets = [wb[n] for n in SAVED_ORDER]
    wb.active = 0
    return wb


def save(run):
    """Build the workbook, save it atomically as <Crop_cd>_<Season Name>_<Crop_Nm>.xlsx and the CSV rows."""
    run.workbook = build(run)
    path = paths.crop_workbook_file(run.state, run.year, run.season_name, run.crop_cd, run.crop_nm)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=path.parent)
    os.close(fd)
    try:
        run.workbook.save(tmp)
        try:
            os.replace(tmp, path)
        except PermissionError as e:
            raise PermissionError(f"{path.name} is open in another program (Excel?) — close it and try again") from e
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    run.path = Path(path)
    ct.save_rows(run)
    return run


# ---------------------------------------------------------------- screen
EDIT = {PREV: {coord: key for key, coord in ct.PREV_CELLS.items()},
        IA: {coord: key for key, coord in ct.DATES.items()},
        CONF: {coord: key for key, coord in ct.REMARKS.items()}}
AREA = {PREV: (4, 2, 10, 42)}                       # D2:J42 — the print area ends at I, the 7th class is in J


def forms(run) -> dict:
    """Tab name -> core.cells.Form of the sheet (entry boxes where the user types)."""
    wb = run.workbook
    theme = theme_colours(wb)
    return {name: form_from_sheet(wb[name], edit=EDIT.get(name), theme=theme, area=AREA.get(name)) for name in TABS}
