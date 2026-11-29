"""Cell: one box of a form-style table (an Access form section) or of a printed form. Services describe a layout
as cells; ui.form_grid draws them (GridTable: rows of cells; FormSheet: a Form) and excel.py writes them."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Cell:
    text: str = ""
    key: str | None = None           # name to read / update the cell later
    edit: bool = False               # data-entry cell
    span: int = 1                    # columns spanned
    kind: str = "value"              # value | head | label | title (Form: also section, bold, plain, fill, footer ...)
    anchor: str = "center"           # center | w (left) | e (right)
    style: dict | None = None        # Form only: overrides of the kind's style (see KIND_STYLE)


# Form box styles: fill (RGB hex or None), bold, border (box | none | bottom | top | tb), size (+ points over the form's
# font size), underline, fmt (Excel number format of a number box), weight (border line: thin | medium).
# A cell's `style` overrides its kind's.
KIND_STYLE = {
    "title": {"bold": True, "size": 4},
    "heading": {"bold": True, "underline": True, "border": "none", "size": 2},     # INTERMEDIATE TABLE "4"
    "subtitle": {"bold": True, "border": "none", "size": 2},
    "section": {"fill": "DCE6F1", "bold": True},
    "label": {"fill": "DCE6F1"},
    "bold": {"bold": True},
    "head": {},
    "plain": {"border": "none"},
    "value": {},
    "fill": {"fill": "EBF1DE"},
    "pink": {"fill": "E6B8B7"},                                                 # data boxes of the T-test sheets
    "footer": {"fill": "E6B8B7", "bold": True, "border": "none"},
    "over": {"border": "bottom"},                                              # numerator of a fraction
    "result": {"bold": True, "border": "none", "size": 2},
    "edit": {"fill": "EBF1DE"},
}
BASE_STYLE = {"fill": None, "bold": False, "border": "box", "size": 0, "underline": False, "fmt": None,
              "weight": "thin", "font": None, "italic": False, "sides": None, "valign": None, "wrap": None, "fg": None}
# a box drawn from an Excel sheet (core.sheet_form) also carries: font (name), italic, border "sides" with
# sides {"l"|"r"|"t"|"b": "thin"|"medium"|"thick"}, valign (top | center | bottom), wrap, fg (text colour)


def style_of(cell: Cell) -> dict:
    out = dict(BASE_STYLE)
    out.update(KIND_STYLE.get("edit" if cell.edit else cell.kind, {}))
    out.update(cell.style or {})
    return out


@dataclass
class Placed:
    """A cell at a fixed place of a form page (row, column of the form's grid; cell.span columns, `rows` rows)."""
    row: int
    col: int
    cell: Cell
    rows: int = 1


@dataclass
class Form:
    """A printed form reproduced box by box (Access report IA.pdf, the T-test sheets): `cols` grid columns of
    `widths` characters, `rows` grid rows of `default_height` points (`heights` per row), the boxes placed on
    them; `hidden_rows` are not shown (rows the original sheet hides). ui.form_grid.FormSheet draws it,
    excel.py writes it with merged cells on one printed page."""
    cols: int
    rows: int
    boxes: list[Placed]
    widths: list[float] | None = None              # characters per column (None: 3.6 each)
    heights: dict[int, float] = field(default_factory=dict)
    default_height: float = 19.0
    hidden_rows: tuple[int, ...] = ()
    font_size: int = 10
    indent: int = 1                                # Excel indent of left-aligned boxes
    font_name: str | None = None                   # None: the app font on screen, Excel's default in the sheet
    valign: str = "center"                         # center | top
    wrap: bool = True                              # wrap text in its box (False: one line, as typed)
    line_color: str = "595959"
    print_area: str | None = None                  # e.g. "B3:W29" (None: every row and column of the form)
    page: dict | None = None                       # own print set-up (scale, margins, view); None: one page

    def width(self, c: int) -> float:
        return self.widths[c] if self.widths else 3.6

    def height(self, r: int) -> float:
        return self.heights.get(r, self.default_height)
