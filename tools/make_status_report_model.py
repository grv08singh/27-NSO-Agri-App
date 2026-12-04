"""Build the Module 7 status-report resources from the owner's reference workbooks (read only):
test-data/05_annexures/TAMILNADU(RB)-(D)Bilingual/

  resources/status_report_model.json.gz   formulas of every sheet in the chain RC7 -> tables / annexures
  resources/status_tables_template.xlsx    layout of Tables.xlsx    (7.2)
  resources/status_annexures_template.xlsx layout of Annexures.xlsx (7.3)

The chain in Excel (README Module 7, §8 F35):
  CY / PY State Details (RC-7 data, Crops)            -> inputs; Module 7 builds them from RC7.csv + Master List
  RC-7 Tables CYS-1 / CYS-2 / PYS-1 / PYS-2           -> Basicdata, yield, villages, Stdev, %se, Table-Yn(o)
  7RC-7 TY-series                                     -> Basicdata, cal, Table Y-8(I) / Y-9(I) / Y-10(I)
  RC-7 TAnnex                                         -> Crops CY / PY, Annex-19 ... Annex-24
  1Tables S-1 (RC7-Y1 ... RC7-Y13), 1Tables 8,9,10-Y (Tab 8 / 9 / 10), 1Annexures(Bi) (year, Annex-XIX ... XXIV)

Kept as formulas: every sheet except the big row-by-row helper sheets (Basicdata, yield, villages, Stdev, %se, cal,
BD CY / BD PY); of those only the heading rows and the first data row are kept, and Module 7 computes them natively
(status_sheets.py). The workbooks' own links ([n]Sheet!A1) are kept with a table n -> book alias.

Templates: the output sheets copied cell by cell (values, fonts, borders, fills, number formats, alignment, merged
cells, column widths, row heights, print set-up); formula cells emptied; sheet protection and links removed.

Usage:  python tools/make_status_report_model.py
"""
from __future__ import annotations

import gzip
import html
import json
import posixpath
import re
import sys
import zipfile
from copy import copy
from pathlib import Path
from urllib.parse import unquote

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.formula import ArrayFormula

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from krishi_soft.core import paths  # noqa: E402

SRC = ROOT / "test-data" / "05_annexures" / "TAMILNADU(RB)-(D)Bilingual"
HEAVY = {"Basicdata", "yield", "villages", "Stdev", "%se", "cal", "BD CY", "BD PY"}
TABLES = ["Table-Y1(o)", "Table-Y2(o)", "Table-Y3(o)", "Table-Y4(o)", "Table-Y5(o)", "Table-Y6(o)", "Table-Y7(o)",
          "Table-Y11(o)", "Table-Y12(o)", "Table-Y13(o)"]
RC7_TABLE_HEAVY = ["Basicdata", "yield", "villages", "Stdev", "%se"]
CREDIT = "developed by"                     # cells with this text are dropped from the templates

BOOKS = {      # alias: (file, formula sheets, heavy sheets)
    "SD_CY": ("CY State Details & Capital-N.xlsx", [], []),                  # inputs: built by Module 7
    "SD_PY": ("PY State Details & Capital-N .xlsx", [], []),
    "CY1": ("RC-7 Tables CYS-1.xlsx", ["Crops"] + TABLES, RC7_TABLE_HEAVY),
    "CY2": ("RC-7 Tables CYS-2.xlsx", ["Crops"] + TABLES, RC7_TABLE_HEAVY),
    "PY1": ("RC-7 Tables PYS-1.xlsx", ["Crops"] + TABLES, RC7_TABLE_HEAVY),
    "PY2": ("RC-7 Tables PYS-2.xlsx", ["Crops"] + TABLES, RC7_TABLE_HEAVY),
    "TY": ("7RC-7 TY-series.xlsx", ["Crops", "Table Y-8(I)", "Table Y-9(I)", "Table Y-10(I)"], ["Basicdata", "cal"]),
    "TA": ("RC-7 TAnnex.xlsx", ["Crops CY", "Crops PY", "Annex-19", "Annex-20", "Annex-21", "Annex-22", "Annex-23",
                                "Annex-24"], []),
    "TS1": ("1Tables S-1.xlsx", ["RC7-Y1", "RC7-Y2", "RC7-Y3", "RC7-Y4", "RC7-Y5", "RC7-Y6", "RC7-Y7", "RC7-Y11",
                                 "RC7-Y12", "RC7-Y13"], []),
    "T8910": ("1Tables 8,9,10-Y.xlsx", ["Tab 8", "Tab 9", "Tab 10"], []),
    "ANX": ("1Annexures(Bi).xlsx", ["year", "Annex-XIX", "Annex-XX", "Annex-XXI", "Annex-XXII", "Annex-XXIII",
                                    "Annex-XXIV", "Annex-XXV(S1)"], []),
}
# Constants typed over a link in the reference books: put the link back so the season follows the data.
FIXES = {("TA", "Crops CY", "B5"): "=[5]Crops!B5"}
# Labels Annex-XX borrows from the RC-1 / RC-3 annexure books (not part of RC-7): written in directly.
SUBS = {("ANX", "Annex-XX"): [("'[4]Annex-9'!A$10", '"(%)"'), ("'[1]Annex-7(a)'!A$10", "[2]Crops!$A$5")]}
# Output sheets: (book, sheet, title in the saved workbook), in saved order.
TABLES_OUT = ([("TS1", f"RC7-Y{n}", f"RC7-Y{n}") for n in (1, 2, 3, 4, 5, 6, 7)]
              + [("T8910", t, t) for t in ("Tab 8", "Tab 9", "Tab 10")]
              + [("TS1", f"RC7-Y{n}", f"RC7-Y{n}") for n in (11, 12, 13)]
              + [("TY", t, t) for t in ("Table Y-8(I)", "Table Y-9(I)", "Table Y-10(I)")])
ANNEX_OUT = ([("ANX", s, s) for s in ("Annex-XIX", "Annex-XX", "Annex-XXI", "Annex-XXII", "Annex-XXIII", "Annex-XXIV")]
             + [("ANX", "Annex-XXV(S1)", "Annex-XXV")])     # ICS vs CES yields: values from Module 6 (7.3)
# Annexures filled by hand from outside data: layout only (no formulas in the model); the app writes the headings and
# the values typed on the 7.3 page (annex_manual.py; owner, 2026-12-04, F54). Saved before Annex-XIX.
MANUAL_OUT = [("ANX", s, s) for s in ("Annex-XVI", "Annex-XVII", "Annex-XVIII")]


def links_of(path: Path) -> dict[str, str]:
    """'[n]' index of the workbook's formulas -> file name it points to."""
    z = zipfile.ZipFile(path)
    wb = z.read("xl/workbook.xml").decode("utf-8")
    rels = z.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    rid_target = {m.group(1): m.group(2) for m in re.finditer(r'<Relationship [^>]*Id="([^"]+)"[^>]*Target="([^"]+)"', rels)}
    rid_target.update({m.group(2): m.group(1) for m in re.finditer(r'<Relationship [^>]*Target="([^"]+)"[^>]*Id="([^"]+)"', rels)})
    out = {}
    for n, rid in enumerate(re.findall(r'<externalReference r:id="([^"]+)"', wb), start=1):
        target = posixpath.normpath(posixpath.join("xl", rid_target[rid]))
        link_rels = posixpath.join(posixpath.dirname(target), "_rels", posixpath.basename(target) + ".rels")
        t = re.findall(r'Target="([^"]+)"', z.read(link_rels).decode("utf-8"))
        out[str(n)] = unquote(html.unescape(t[0]).replace("\\", "/")).split("/")[-1]
    return out


def cell_value(v):
    if isinstance(v, ArrayFormula):
        return v.text
    if isinstance(v, (int, float, str, bool)):
        return v
    return None if v is None else str(v)


def read_sheets(path: Path, names: list[str], heavy: list[str]) -> dict[str, dict[str, object]]:
    wb = load_workbook(path, read_only=True, data_only=False)
    out = {}
    for name in names + heavy:
        ws = wb[name]
        cells = {}
        limit = 3 if name in heavy else None
        for row in ws.iter_rows(max_row=limit):
            for c in row:
                v = cell_value(getattr(c, "value", None))
                if v is not None and hasattr(c, "coordinate"):
                    cells[c.coordinate] = v
        if name in heavy and (ws.max_row or 0) > 3:   # a totals row under the data (villages!C2502 ...)
            for row in ws.iter_rows(min_row=ws.max_row, max_row=ws.max_row):
                for c in row:
                    v = cell_value(getattr(c, "value", None))
                    if isinstance(v, str) and v.startswith("=") and hasattr(c, "coordinate"):
                        cells[c.coordinate] = v
        if name == "villages":                       # the district x village list (A:B) is typed in
            for r, (a, b) in enumerate(ws.iter_rows(min_row=2, max_col=2, values_only=True), start=2):
                if a is not None:
                    cells[f"A{r}"], cells[f"B{r}"] = a, b
        out[name] = cells
    wb.close()
    return out


def build_model() -> dict:
    by_file = {f: alias for alias, (f, _, _) in BOOKS.items()}
    model = {"books": {}}
    for alias, (file, sheets, heavy) in BOOKS.items():
        if not sheets and not heavy:
            model["books"][alias] = {"file": file, "links": {}, "sheets": {}, "native": {}}
            continue
        path = SRC / file
        links = {n: by_file.get(f) for n, f in links_of(path).items()}
        data = read_sheets(path, sheets, heavy)
        for (b, s, cell), formula in FIXES.items():
            if b == alias:
                data[s][cell] = formula
        for (b, s), subs in SUBS.items():
            if b == alias:
                for cell, v in data[s].items():
                    if isinstance(v, str) and v.startswith("="):
                        for old, new in subs:
                            v = v.replace(old, new)
                        data[s][cell] = v
        model["books"][alias] = {"file": file, "links": links,
                                 "sheets": {s: data[s] for s in sheets},
                                 "native": {s: data[s] for s in heavy}}
        print(f"{alias:6s} {file:28s} links={links}")
    model["tables_out"] = TABLES_OUT
    model["annexures_out"] = ANNEX_OUT
    return model


# ---------------------------------------------------------------- templates
def is_credit(v) -> bool:
    """A 'Developed by: ...' line of the reference workbooks: not copied to the app's workbooks."""
    return isinstance(v, str) and CREDIT in v.lower()


def copy_sheet(src, dst_wb, title: str) -> None:
    ws = dst_wb.create_sheet(title)
    for row in src.iter_rows():
        for c in row:
            if c.__class__.__name__ == "MergedCell":
                continue
            v = c.value
            n = ws.cell(row=c.row, column=c.column)
            if isinstance(v, (str, ArrayFormula)) and (isinstance(v, ArrayFormula) or v.startswith("=")):
                n.value = None                         # the app writes the value
            elif is_credit(v):
                n.value = None                         # "Developed by ..." lines are left out (README F38)
            else:
                n.value = v
            if c.has_style:
                n.font, n.border, n.fill = copy(c.font), copy(c.border), copy(c.fill)
                n.number_format, n.alignment = c.number_format, copy(c.alignment)
    for rg in src.merged_cells.ranges:
        ws.merge_cells(str(rg))
    for k, d in src.column_dimensions.items():
        nd = ws.column_dimensions[k]
        nd.width, nd.hidden = d.width, d.hidden
        nd.min, nd.max = d.min, d.max
    for k, d in src.row_dimensions.items():
        ws.row_dimensions[k].height, ws.row_dimensions[k].hidden = d.height, d.hidden
    ws.page_setup.orientation = src.page_setup.orientation
    ws.page_setup.paperSize = src.page_setup.paperSize
    ws.page_setup.scale = src.page_setup.scale
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = src.page_setup.fitToWidth, src.page_setup.fitToHeight
    ws.sheet_properties.pageSetUpPr = copy(src.sheet_properties.pageSetUpPr)
    ws.page_margins = copy(src.page_margins)
    ws.print_options = copy(src.print_options)
    if src.print_area:
        ws.print_area = src.print_area
    ws.print_title_rows, ws.print_title_cols = src.print_title_rows, src.print_title_cols
    ws.sheet_view.zoomScale = src.sheet_view.zoomScale
    ws.sheet_view.showGridLines = src.sheet_view.showGridLines
    ws.freeze_panes = src.freeze_panes
    ws.sheet_format = copy(src.sheet_format)


def build_template(outputs: list[tuple[str, str]], target: Path) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    loaded = {}
    for alias, sheet, title in outputs:
        file = BOOKS[alias][0]
        if file not in loaded:
            loaded[file] = load_workbook(SRC / file, read_only=False, keep_links=False)
        copy_sheet(loaded[file][sheet], wb, title)
    target.parent.mkdir(parents=True, exist_ok=True)
    wb.save(target)
    print("template", target.name, [t for _, _, t in outputs])


def main() -> None:
    model = build_model()
    out = paths.status_model_file()
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        json.dump(model, fh, ensure_ascii=False, separators=(",", ":"))
    print("model", out, out.stat().st_size // 1024, "KB")
    build_template(TABLES_OUT, paths.status_tables_template())
    build_template(MANUAL_OUT + ANNEX_OUT, paths.status_annexures_template())


if __name__ == "__main__":
    main()
