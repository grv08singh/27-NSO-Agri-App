"""Build resources/cotton_estimate_template.xlsx from the owner's reference workbook
test-data/04_estimate/Cotton-4-picking/KH_4_Picking_Cotton_Estimate.xlsx (read only).

The template keeps every sheet's layout, fonts, borders, fills, number formats, column widths, row heights and print
set-up; Module 6 (cotton.py / cotton_book.py) fills in the values. Done once, so the app never loads the 24,000-formula
helper sheet `cal`:
  - sheet `cal` and the defined names are removed (the app computes what `cal` did);
  - every formula cell is emptied (its style stays; the app writes the value);
  - BD sheets keep their 4 heading rows and two data rows (styles of expt I / II), the rest of the rows is removed;
  - the sample values (weights, years, dates) are cleared;
  - sheets renamed to the screen's names and put in the saved order.

Usage:  python tools/make_cotton_template.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from krishi_soft.core import paths  # noqa: E402

SOURCE = ROOT / "test-data" / "04_estimate" / "Cotton-4-picking" / "KH_4_Picking_Cotton_Estimate.xlsx"
RENAME = {"conf(p)": "Confidential", "T-test": "T-test", "info(p)": "Information Accompanying",
          "Cotton": "Calculations", "Prev_year_details": "Prev_year_details", "BD-(Group-B)": "BD-Cotton_B",
          "BD-Group-(A)": "BD-Cotton_A"}
KEEP_ROWS = {"BD-Group-(A)": 6, "BD-(Group-B)": 6, "Cotton": 87, "conf(p)": 40, "info(p)": 61, "T-test": 28,
             "Prev_year_details": 67}
CLEAR = {"BD-Group-(A)": ["A5:O6"], "BD-(Group-B)": ["A5:M6"],
         "Prev_year_details": ["D25:D29"], "info(p)": ["B57", "C59"]}


def build(source: Path = SOURCE, target: Path | None = None) -> Path:
    target = target or paths.cotton_template_file()
    wb = load_workbook(source)
    del wb["cal"]
    for name in list(wb.defined_names):
        del wb.defined_names[name]
    for ws in wb.worksheets:
        keep = KEEP_ROWS[ws.title]
        for rng in list(ws.merged_cells.ranges):
            if rng.min_row > keep:
                ws.unmerge_cells(str(rng))
        if ws.max_row > keep:
            ws.delete_rows(keep + 1, ws.max_row - keep)
        ws.row_breaks.brk = [b for b in ws.row_breaks.brk if b.id <= keep]
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    c.value = None
        for rng in CLEAR.get(ws.title, []):
            for row in ws[rng] if ":" in rng else [[ws[rng]]]:
                for c in row:
                    c.value = None
    for old, new in RENAME.items():
        wb[old].title = new
    wb._sheets = [wb[n] for n in RENAME.values()]
    wb.active = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    wb.save(target)
    return target


if __name__ == "__main__":
    print("written", build())
