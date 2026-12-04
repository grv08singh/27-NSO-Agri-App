"""7.2 Tables and 7.3 Annexures (README Module 7.2 / 7.3, §8 F35).

Both evaluate the reference workbooks' formulas (report_model) on the State Details books built from RC7.csv
(inputs) and write every formula cell's value into the layout template (fonts, borders, merges, widths and print
set-up of the reference sheets):
  Tables.xlsx     RC7-Y1 ... RC7-Y7, Tab 8 / 9 / 10, RC7-Y11 ... RC7-Y13, Table Y-8(I) / Y-9(I) / Y-10(I)
  Annexures.xlsx  Annex-XVI / XVII / XVIII typed on the 7.3 page (annex_manual.py, F54), Annex-XIX ... Annex-XXIV,
                  + Annex-XXV: ICS (Central / State / Pooled-Combined) and CES yield and
                  %SE of the latest five years from each year's All_Crops.csv (in Excel typed by hand; here
                  filled in / corrected on the 7.3 page first and saved there — yields.py, F52).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook

from krishi_soft.core import paths
from krishi_soft.core.codes import clean, pad
from krishi_soft.core.xlcalc import Engine, XLError
from krishi_soft.core.years import shift_label
from krishi_soft.modules.m06_estimates import store
from krishi_soft.modules.m06_estimates.info import with_se
from krishi_soft.modules.m07_status_report import annex_manual, inputs, report_model

YIELD_SHEET = "Annex-XXV"                     # the ICS vs CES yield table (input of 7.4 Charts)
YEARS = 5
# Annex-XXV: crop i (0-based) of a block starts at row first + 3 i (Central, State, Pooled); year k of the 5 years
# (0 = selected year, going back) is block k // 2, left (C..G) for even k, right (H..L) for odd k.
YIELD_BLOCKS = [11, 57, 103]
YIELD_SIDES = [3, 8]                          # columns C and H: ICS yield, %SE, CES yield, %SE, delta %
SAMPLES = ["Central", "State", "Pooled"]
CREDIT = "developed by"                       # a cell with this text is emptied in every Module 7 workbook (F38)


@dataclass
class Report:
    path: Path
    sheets: list[str]                         # sheet titles of the saved workbook (nothing is shown on screen)
    warnings: list[str] = field(default_factory=list)
    saved: int = 0                            # 7.3: yields typed on the page and saved before this run (F52)


def _cell_value(v):
    if isinstance(v, XLError):
        return str(v)
    if isinstance(v, str) and CREDIT in v.lower():
        return None
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return int(v)
    if isinstance(v, str) and v.startswith("="):
        return "'" + v
    return v


def strip_credits(wb) -> int:
    """Empty every cell (and header / footer part) whose text contains 'Developed by' — the reference workbooks'
    author line; returns the number of cells emptied."""
    n = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and CREDIT in c.value.lower() and c.__class__.__name__ != "MergedCell":
                    c.value = None
                    n += 1
        for hf in (ws.oddHeader, ws.oddFooter, ws.evenHeader, ws.evenFooter, ws.firstHeader, ws.firstFooter):
            for part in (hf.left, hf.center, hf.right):
                if part.text and CREDIT in part.text.lower():
                    part.text = None
    return n


def _save(wb, path: Path) -> Path:
    strip_credits(wb)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.stem + ".tmp" + path.suffix)
    wb.save(tmp)
    os.replace(tmp, path)
    return path


def _meaningful(v) -> bool:
    """A value that makes its row worth showing: a number (0 too) or text with a letter / digit."""
    if v is None or isinstance(v, XLError):
        return False
    if isinstance(v, (int, float)):
        return True
    return any(ch.isalnum() for ch in str(v))


def _rows_for_data(ws, decided: dict[int, bool]) -> None:
    """Show the rows that have data, hide the empty slots (crop / district rows the reference author hid by hand
    for their state): a row with formulas is shown when one of them has a value; the other rows of a vertically
    merged box follow its first row; rows without formulas keep the template's setting."""
    follow = dict(decided)
    for rg in ws.merged_cells.ranges:
        if rg.min_row in decided:
            for r in range(rg.min_row + 1, rg.max_row + 1):
                follow.setdefault(r, decided[rg.min_row])
    for r, show in follow.items():
        ws.row_dimensions[r].hidden = not show


def _fill(eng: Engine, wb, kind: str) -> None:
    for alias, sheet, title in report_model.outputs(kind):
        ws = wb[title]
        decided: dict[int, bool] = {}
        for r, c in report_model.sheet_cells(alias, sheet):
            v = eng.value(alias, sheet, r, c)
            decided[r] = decided.get(r, False) or _meaningful(v)
            cell = ws.cell(row=r, column=c)
            if cell.__class__.__name__ != "MergedCell":
                cell.value = _cell_value(v)
        _rows_for_data(ws, decided)


def _start(state: str, year: str, season: str):
    ctx = inputs.context(state, year, season)
    books, warnings = inputs.input_books(ctx)
    return ctx, report_model.engine(books), warnings


def generate_tables(state: str, year: str, season: str) -> Report:
    ctx, eng, warnings = _start(state, year, season)
    wb = load_workbook(paths.status_tables_template())
    _fill(eng, wb, "tables")
    path = _save(wb, paths.tables_file(state, year, ctx.season_name))
    return Report(path, wb.sheetnames, warnings)


# ---------------------------------------------------------------- Annex-XXV (Module 6 yields)
def _number(v) -> float | None:
    try:
        x = float(clean(v))
    except ValueError:
        return None
    return x if x == x else None


def yield_rows(state: str, year: str, ctx: inputs.Context) -> dict[tuple[int, int], dict]:
    """{(crop index, year index): {'Central': (yield, %se), 'State': ..., 'Pooled': ..., 'CES': (yield, %se)}}"""
    out = {}
    for k in range(YEARS):
        y = shift_label(year, -k)
        df = store.all_crops(state, y, ctx.season_name)
        for i, crop in enumerate(ctx.crops):
            cd = pad(str(crop.code), 2)
            row = {}
            for s in SAMPLES:
                r = store.crop_row(df, ctx.season, cd, s)
                if not r and s == "Pooled":                                 # cotton: Combined (SAMPLE_CODE 4)
                    r = store.crop_row(df, ctx.season, cd, "Combined")
                row[s] = (_number(r.get("YIELD")), _number(r.get("PCT_SE"))) if r else (None, None)
            ces = store.ces_of(df, ctx.season, cd, "Pooled") if not df.empty else ("", "")
            row["CES"] = (_number(ces[0]), _number(ces[1]))
            out[(i, k)] = row
    return out


def fill_yields(ws, rows: dict, n_crops: int) -> int:
    """Write Annex-XXV; returns the number of values written. CES yield, CES %SE and delta % (POOLED ONLY: ICS Pooled
    against CES) are one box per crop (merged over its three rows): written in its top cell."""
    written = 0
    for (i, k), row in rows.items():
        if i >= n_crops:
            continue
        first = YIELD_BLOCKS[k // 2] + 3 * i
        c0 = YIELD_SIDES[k % 2]
        for j, s in enumerate(SAMPLES):
            y, se = row[s]
            for col, v in ((c0, y), (c0 + 1, se)):
                if v is not None:
                    ws.cell(row=first + j, column=col).value = v
                    written += 1
        cy, cse = row["CES"]
        if cy is not None:
            ws.cell(row=first, column=c0 + 2).value = cy
            written += 1
        if cse is not None:
            ws.cell(row=first, column=c0 + 3).value = cse
        ics = row["Pooled"][0]
        if ics is not None and cy:
            ws.cell(row=first, column=c0 + 4).value = round((ics - cy) * 100 / cy, 2)
    return written


def generate_annexures(state: str, year: str, season: str) -> Report:
    ctx, eng, warnings = _start(state, year, season)
    wb = load_workbook(paths.status_annexures_template())
    _fill(eng, wb, "annexures")
    rows = yield_rows(state, year, ctx)
    if not fill_yields(wb[YIELD_SHEET], rows, len(ctx.crops)):
        warnings.append(f"{YIELD_SHEET}: no estimates in Module 6 (All_Crops.csv) for {ctx.season_name} "
                        f"{shift_label(year, -(YEARS - 1))} to {year} — the yields are empty.")
    ces = {}                                          # Annex-XVII: the CES yield (% S.E.) of this and the previous year
    for y in (year, shift_label(year, -1)):
        df = store.all_crops(state, y, ctx.season_name)
        for c in ctx.crops:
            if not df.empty:
                ces[(pad(str(c.code), 2), y)] = with_se(*store.ces_of(df, ctx.season, pad(str(c.code), 2), "Pooled"))
    warnings += annex_manual.fill(wb, ctx, annex_manual.load(state, year, season, ctx), ces)
    path = _save(wb, paths.annexures_file(state, year, ctx.season_name))
    return Report(path, wb.sheetnames, warnings)
