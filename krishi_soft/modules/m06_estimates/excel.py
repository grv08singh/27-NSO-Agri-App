"""Write Module 6 pages to sheets of an .xlsx workbook (openpyxl), replacing a sheet of the same name.

A page is a list of blocks:
    ("title", "INTERMEDIATE TABLE")
    ("fields", [("State", "Tamil Nadu"), ("Year", "2025-26"), ...], 4)  label / value pairs, n pairs per row
                                                                        (optional, default 3)
    ("table", DataFrame, {"headings": {column: caption}, "numbered": True, "text": [columns], "caption": str})
              optional: captions instead of the column names, a row 1, 2, 3 ... above, columns kept as text
              (codes such as district 05 and 12 both stay text, left aligned), a bold line above the table
    ("text", "a note")
or a single ("form", core.cells.Form) — a printed form reproduced box by box (merged cells), on one page.

Every sheet is set up for printing: A4, landscape, "Fit All Columns on One Page". Column widths come from the
table values (long headings wrap instead of widening a column); header fields of a page with tables are
written as "label: value" boxes laid over the table columns so they do not widen them.
"""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from krishi_soft.core.cells import style_of

HEAD_FILL = PatternFill("solid", fgColor="2E6B30")
LABEL_FILL = PatternFill("solid", fgColor="EEF3E2")
THIN = Side(style="thin", color="9AAE8C")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
PAIRS_PER_ROW = 3


def sheet_title(name: str) -> str:
    return re.sub(r"[\[\]:*?/\\]", "-", name)[:31]


def _value(v):
    """Numbers stay numbers in Excel; everything else as text."""
    if v is None:
        return ""
    if isinstance(v, (int, float)):
        return "" if isinstance(v, float) and v != v else v
    s = str(v)
    try:
        f = float(s)
        if f == f and abs(f) != float("inf") and s.strip() and not s.endswith(".") and not (
                len(s) > 1 and s.startswith("0") and not s.startswith("0.")):          # keep codes "01" and "1."
            return int(f) if f.is_integer() and "." not in s else f
    except ValueError:
        pass
    return s


def _text(v) -> str:
    return "" if v is None or (isinstance(v, float) and v != v) else str(v)


def _table_opts(block) -> dict:
    opts = dict(block[2]) if len(block) > 2 and isinstance(block[2], dict) else {}
    if len(block) > 2 and isinstance(block[2], str) and block[2]:
        opts["caption"] = block[2]
    return opts


def _widths(blocks) -> dict[int, int]:
    """Column widths (characters) needed by the tables: values, and the longest word of each heading."""
    widths: dict[int, int] = {}
    for block in blocks:
        if block[0] != "table":
            continue
        df, opts = block[1], _table_opts(block)
        for j, col in enumerate(df.columns, start=1):
            head = str(opts.get("headings", {}).get(col, col))
            need = max([len(w) for w in head.split()] + [len(_text(v)) for v in df[col]] + [3])
            widths[j] = max(widths.get(j, 4), min(60, need + 2))
    return widths


# Form boxes (core.cells.Form: Information Accompanying as IA.pdf, the T-test sheets) — styles in core.cells
FORM_SIDE = Side(style="thin", color="595959")


def _write_form(ws, form) -> None:
    """Each box merged over its columns / rows, styled as on the printed form; the sheet prints on one page."""
    for c in range(form.cols):
        ws.column_dimensions[get_column_letter(c + 1)].width = form.width(c)
    for r in range(form.rows):
        ws.row_dimensions[r + 1].height = form.height(r)
        if r in form.hidden_rows:
            ws.row_dimensions[r + 1].hidden = True
    for p in form.boxes:
        cell, st = p.cell, style_of(p.cell)
        r0, c0 = p.row + 1, p.col + 1
        r1, c1 = r0 + p.rows - 1, c0 + cell.span - 1
        box = st["border"] == "box"
        line = Side(style=st["weight"], color=form.line_color)
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                x = ws.cell(row=r, column=c)
                if st["border"] != "none":
                    x.border = Border(left=line if (box and c == c0) else Side(),
                                      right=line if (box and c == c1) else Side(),
                                      top=line if (r == r0 and st["border"] in ("box", "top", "tb")) else Side(),
                                      bottom=line if (r == r1 and st["border"] in ("box", "bottom", "tb")) else Side())
                if st["fill"]:
                    x.fill = PatternFill("solid", fgColor=st["fill"])
        x = ws.cell(row=r0, column=c0, value=_value(cell.text))         # numbers stay numbers, labels text
        if cell.key == "c:ID" or (cell.edit and not isinstance(x.value, (int, float))):
            x.value, x.number_format = _text(cell.text), "@"
        if st["fmt"] and isinstance(x.value, (int, float)):
            x.number_format = st["fmt"]
        if isinstance(x.value, str) and x.value.startswith("="):
            x.data_type = "s"                    # a label such as "=   √", not a formula
        x.font = Font(name=form.font_name, bold=st["bold"], size=form.font_size + st["size"],
                      underline="single" if st["underline"] else None)
        x.alignment = Alignment(horizontal={"w": "left", "e": "right"}.get(cell.anchor, "center"),
                                vertical=form.valign, wrap_text=form.wrap,
                                indent=form.indent if cell.anchor == "w" else 0)
        if c1 > c0 or r1 > r0:
            ws.merge_cells(start_row=r0, start_column=c0, end_row=r1, end_column=c1)
    ws.print_area = form.print_area or f"A1:{get_column_letter(form.cols)}{form.rows}"
    if form.page:                                # the original sheet's own set-up (Confidential: conf('P))
        _own_page_setup(ws, form.page)
        return
    _print_setup(ws)
    ws.page_setup.fitToHeight = 1                # Fit Sheet on One Page


def _own_page_setup(ws, page: dict) -> None:
    """Print set-up and view copied from an original sheet: A4, orientation, scale (no fit to page), margins,
    centring, Page Break Preview with its zoom."""
    from openpyxl.worksheet.properties import PageSetupProperties
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = page.get("orientation", "landscape")
    ws.page_setup.scale = page.get("scale", 100)
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=False)
    m = page.get("margins", {})
    for k in ("left", "right", "top", "bottom", "header", "footer"):
        if k in m:
            setattr(ws.page_margins, k, m[k])
    ws.print_options.horizontalCentered = page.get("center", True)
    ws.print_options.verticalCentered = page.get("center", True)
    if page.get("view"):
        ws.sheet_view.view = page["view"]
        ws.sheet_view.zoomScale = page.get("zoom", 100)
        ws.sheet_view.zoomScaleSheetLayoutView = page.get("zoom", 100)


def _write_blocks(ws, blocks) -> None:
    if len(blocks) == 1 and blocks[0][0] == "form":
        _write_form(ws, blocks[0][1])
        return
    row = 1
    widths = _widths(blocks)
    has_table = bool(widths)
    pair_widths: dict[int, int] = {}

    for block in blocks:
        kind = block[0]
        if kind == "title":
            c = ws.cell(row=row, column=1, value=block[1])
            c.font = Font(bold=True, size=14, color="2E6B30")
            row += 2
        elif kind == "text":
            ws.cell(row=row, column=1, value=block[1]).font = Font(italic=True)
            row += 1
        elif kind == "fields":
            pairs = list(block[1])
            per_row = block[2] if len(block) > 2 and block[2] else PAIRS_PER_ROW
            for k in range(0, len(pairs), per_row):
                if has_table:
                    _field_boxes(ws, row, pairs[k:k + per_row], widths)
                else:
                    for j, (label, value) in enumerate(pairs[k:k + per_row]):
                        lc = ws.cell(row=row, column=1 + 2 * j, value=label)
                        lc.font, lc.fill, lc.border = Font(bold=True), LABEL_FILL, BOX
                        vc = ws.cell(row=row, column=2 + 2 * j, value=_value(value))
                        vc.border, vc.alignment = BOX, Alignment(horizontal="left")
                        for col, v in ((1 + 2 * j, label), (2 + 2 * j, value)):
                            pair_widths[col] = max(pair_widths.get(col, 8), min(60, len(_text(v)) + 2))
                row += 1
            row += 1
        elif kind == "table":
            df: pd.DataFrame = block[1]
            opts = _table_opts(block)
            if opts.get("caption"):
                ws.cell(row=row, column=1, value=opts["caption"]).font = Font(bold=True, size=12)
                row += 1
            heads = [str(opts.get("headings", {}).get(col, col)) for col in df.columns]
            if opts.get("numbered"):
                for j in range(1, len(heads) + 1):
                    c = ws.cell(row=row, column=j, value=j)
                    c.font, c.fill, c.border = Font(bold=True), LABEL_FILL, BOX
                    c.alignment = Alignment(horizontal="center")
                row += 1
            lines = 1
            for j, head in enumerate(heads, start=1):
                c = ws.cell(row=row, column=j, value=head)
                c.font, c.fill, c.border = Font(bold=True, color="FFFFFF"), HEAD_FILL, BOX
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                lines = max(lines, -(-len(head) // max(1, widths.get(j, 8) - 1)))
            if lines > 1:
                ws.row_dimensions[row].height = 15 * lines
            row += 1
            text_cols = set(opts.get("text", []))
            for rec in df.itertuples(index=False):
                for j, (col, v) in enumerate(zip(df.columns, rec), start=1):
                    if col in text_cols:
                        c = ws.cell(row=row, column=j, value=_text(v))
                        c.number_format, c.alignment = "@", Alignment(horizontal="left")
                    else:
                        c = ws.cell(row=row, column=j, value=_value(v))
                    c.border = BOX
                row += 1
            row += 1
    for col, w in {**pair_widths, **widths}.items():
        ws.column_dimensions[get_column_letter(col)].width = w
    _print_setup(ws)


def _field_boxes(ws, row: int, pairs, widths: dict[int, int]) -> None:
    """"label: value" boxes side by side, each merged over as many table columns as its text needs."""
    col = 1
    for label, value in pairs:
        text = f"{label}: {_text(value)}" if _text(value) else f"{label}:"
        end, room = col, widths.get(col, 8)
        while room < len(text) + 2:
            end += 1
            room += widths.get(end, 8)
        c = ws.cell(row=row, column=col, value=text)
        c.font, c.fill, c.border = Font(bold=True), LABEL_FILL, BOX
        c.alignment = Alignment(horizontal="left")
        if end > col:
            ws.merge_cells(start_row=row, start_column=col, end_row=row, end_column=end)
        col = end + 1


def _print_setup(ws) -> None:
    """A4, landscape, Fit All Columns on One Page (width 1 page, height automatic; a form sheet: one page).
    A sheet in Page Break Preview keeps the set-up copied from its original (_own_page_setup)."""
    if ws.sheet_view.view == "pageBreakPreview":
        return
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1 if str(ws.page_setup.fitToHeight) == "1" else 0     # a form sheet keeps one page
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.5
    ws.print_options.horizontalCentered = True


def write_sheets(path: Path, pages: dict[str, list], order: list[str] | None = None,
                 drop: list[str] | None = None) -> Path:
    """Write each page to its own sheet (replacing a sheet of the same name) in one save; `order` lists sheet
    names to place first. The file is written to a temp file and moved into place (atomic)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = load_workbook(path) if path.exists() else Workbook()
    fresh = not path.exists()
    for name in drop or []:                     # sheets of an earlier layout
        if sheet_title(name) in wb.sheetnames and len(wb.sheetnames) > 1:
            del wb[sheet_title(name)]
    for name, blocks in pages.items():
        title = sheet_title(name)
        if title in wb.sheetnames:
            del wb[title]
        _write_blocks(wb.create_sheet(title), blocks)
    if fresh and "Sheet" in wb.sheetnames and len(wb.sheetnames) > 1:
        del wb["Sheet"]
    for ws in wb.worksheets:                    # sheets written earlier get the print set-up too
        _print_setup(ws)
    if order:
        first = [wb[sheet_title(n)] for n in order if sheet_title(n) in wb.sheetnames]
        wb._sheets = first + [s for s in wb._sheets if s not in first]
        wb.active = 0
    fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=path.parent)
    os.close(fd)
    try:
        wb.save(tmp)
        try:
            os.replace(tmp, path)
        except PermissionError as e:
            raise PermissionError(f"{path.name} is open in another program (Excel?) — close it and try again") from e
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return path


def sheet_names(path: Path) -> list[str]:
    if not Path(path).exists():
        return []
    wb = load_workbook(path, read_only=True)
    try:
        return list(wb.sheetnames)
    finally:
        wb.close()                                # read-only books keep the file open until closed
