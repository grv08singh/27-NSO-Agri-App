"""An Excel worksheet (openpyxl) -> core.cells.Form, so a sheet written from a template is shown on screen exactly as
it is saved: the print area's cells at their places, merged cells, column widths and row heights, hidden rows and
columns, fonts (name, size, bold, italic, underline, colour), fills (theme colours resolved with their tint), the
border of every side, alignment, wrapping and the number format of each value (no tkinter here).

form_from_sheet(ws, edit={"E6": "PREPARED_BY", ...})  -> Form; the listed cells become entry boxes (key = the value).
"""
from __future__ import annotations

import colorsys
import re
from datetime import date, datetime

from openpyxl.utils import column_index_from_string, get_column_letter, range_boundaries

from krishi_soft.core.cells import Cell, Form, Placed

THEME_ORDER = ["lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
               "hlink", "folHlink"]                 # index of a theme colour in a fill / font
DEFAULT_THEME = {"lt1": "FFFFFF", "dk1": "000000", "lt2": "EEECE1", "dk2": "1F497D", "accent1": "4F81BD",
                 "accent2": "C0504D", "accent3": "9BBB59", "accent4": "8064A2", "accent5": "4BACC6",
                 "accent6": "F79646", "hlink": "0000FF", "folHlink": "800080"}
WEIGHT = {"hair": "thin", "thin": "thin", "dotted": "thin", "dashed": "thin", "dashDot": "thin", "dashDotDot": "thin",
          "medium": "medium", "mediumDashed": "medium", "mediumDashDot": "medium", "mediumDashDotDot": "medium",
          "slantDashDot": "medium", "thick": "thick", "double": "thick"}


def theme_colours(wb) -> dict[str, str]:
    xml = wb.loaded_theme.decode("utf-8", "ignore") if getattr(wb, "loaded_theme", None) else ""
    out = dict(DEFAULT_THEME)
    for name, rgb, last in re.findall(r'<a:(dk1|lt1|dk2|lt2|accent\d|hlink|folHlink)>\s*<a:(?:srgbClr val="(\w+)"|'
                                      r'sysClr [^>]*lastClr="(\w+)")', xml):
        out[name] = rgb or last
    return out


def _tint(rgb: str, tint: float) -> str:
    """Excel's tint: luminance darkened (tint < 0) or lightened (tint > 0) in HLS."""
    r, g, b = (int(rgb[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = l * (1 + tint) if tint < 0 else l * (1 - tint) + tint
    r, g, b = colorsys.hls_to_rgb(h, max(0, min(1, l)), s)
    return "".join(f"{round(v * 255):02X}" for v in (r, g, b))


def colour(c, theme: dict[str, str]) -> str | None:
    """openpyxl Color -> RRGGBB (None: automatic / none)."""
    if c is None:
        return None
    if c.type == "rgb" and isinstance(c.rgb, str) and len(c.rgb) >= 6:
        return None if c.rgb in ("00000000",) else c.rgb[-6:].upper()
    if c.type == "theme" and c.theme is not None and c.theme < len(THEME_ORDER):
        return _tint(theme[THEME_ORDER[c.theme]], c.tint or 0)
    if c.type == "indexed" and c.indexed is not None:
        from openpyxl.styles.colors import COLOR_INDEX
        if c.indexed < len(COLOR_INDEX) and c.indexed not in (64, 65):
            return COLOR_INDEX[c.indexed][-6:].upper()
    return None


# ---------------------------------------------------------------- number formats
def display(value, fmt: str = "General") -> str:
    """The text Excel shows for a value with a (simple) number format."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (datetime, date)):
        return value.strftime("%d-%m-%Y")
    if not isinstance(value, (int, float)):
        return str(value)
    fmt = (fmt or "General").split(";")[0]
    if fmt in ("General", "@"):
        if float(value).is_integer() and abs(value) < 1e15:
            return str(int(value))
        return f"{value:.10g}"
    m = re.fullmatch(r"(#,##)?0(?:\.(0+))?(%?)", fmt.replace("\\", "").replace('"', ""))
    if not m:
        return display(value)
    places = len(m.group(2) or "")
    v = value * 100 if m.group(3) else value
    text = f"{v:,.{places}f}" if m.group(1) else f"{v:.{places}f}"
    return text + m.group(3)


# ---------------------------------------------------------------- the form
def _area(ws) -> tuple[int, int, int, int]:
    pa = ws.print_area
    if pa:
        pa = pa if isinstance(pa, str) else pa[0]
        ref = pa.split("!")[-1].replace("$", "").split(",")[0]
        return range_boundaries(ref)                # min_col, min_row, max_col, max_row
    return 1, 1, ws.max_column, ws.max_row


def _widths(ws, c0: int, c1: int) -> dict[int, tuple[float, bool]]:
    default = ws.sheet_format.defaultColWidth or ((ws.sheet_format.baseColWidth or 8) + 0.71)
    out = {c: (default, False) for c in range(c0, c1 + 1)}
    for key, dim in ws.column_dimensions.items():
        lo = dim.min or column_index_from_string(key)
        hi = dim.max or lo
        for c in range(max(lo, c0), min(hi, c1) + 1):
            out[c] = (dim.width if dim.width else default, bool(dim.hidden))
    return out


def form_from_sheet(ws, edit: dict[str, str] | None = None, theme: dict[str, str] | None = None,
                    area: tuple[int, int, int, int] | None = None) -> Form:
    """The worksheet's print area (or `area` = min_col, min_row, max_col, max_row) as a Form at base font size 10
    (Excel's Arial 10); cell sizes / fonts are carried per box."""
    edit = edit or {}
    theme = theme or theme_colours(ws.parent)
    c0, r0, c1, r1 = area or _area(ws)
    widths = _widths(ws, c0, c1)
    default_h = ws.sheet_format.defaultRowHeight or 15
    heights, hidden_rows = {}, []
    for r in range(r0, r1 + 1):
        d = ws.row_dimensions.get(r) if hasattr(ws.row_dimensions, "get") else ws.row_dimensions[r]
        heights[r - r0] = (d.height if d is not None and d.height else default_h)
        if d is not None and d.hidden:
            hidden_rows.append(r - r0)
    hidden_cols = {c for c, (_w, h) in widths.items() if h}
    merged = {}
    covered = set()
    for rng in ws.merged_cells.ranges:
        if rng.max_row < r0 or rng.min_row > r1 or rng.max_col < c0 or rng.min_col > c1:
            continue
        top, left = max(rng.min_row, r0), max(rng.min_col, c0)
        merged[(top, left)] = (min(rng.max_row, r1), min(rng.max_col, c1))
        for rr in range(top, min(rng.max_row, r1) + 1):
            for cc in range(left, min(rng.max_col, c1) + 1):
                if (rr, cc) != (top, left):
                    covered.add((rr, cc))
    boxes = []
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            if (r, c) in covered or c in hidden_cols:
                continue
            x = ws.cell(row=r, column=c)
            coord = f"{get_column_letter(c)}{r}"
            br, bc = merged.get((r, c), (r, c))
            # the border of a merged range is on its outer cells
            sides = {}
            for side, rr, cc in (("left", r, c), ("right", r, bc), ("top", r, c), ("bottom", br, c)):
                s = getattr(ws.cell(row=rr, column=cc).border, side)
                if s is not None and s.style:
                    sides[side[0]] = WEIGHT.get(s.style, "thin")
            fill = colour(x.fill.fgColor, theme) if x.fill is not None and x.fill.fill_type == "solid" else None
            if x.value is None and not sides and not fill and coord not in edit:
                continue
            f = x.font
            al = x.alignment
            h = al.horizontal or "general"
            if h == "general":
                h = "right" if isinstance(x.value, (int, float)) and not isinstance(x.value, bool) else "left"
            anchor = {"left": "w", "right": "e", "fill": "w", "justify": "w", "distributed": "w"}.get(h, "center")
            style = {"font": f.name, "size": (f.sz or 10) - 10, "bold": bool(f.b), "italic": bool(f.i),
                     "underline": bool(f.u), "border": "sides", "sides": sides, "fill": fill,
                     "valign": {"top": "top", "center": "center", "justify": "center", "distributed": "center"}
                     .get(al.vertical or "bottom", "bottom"),
                     "wrap": bool(al.wrap_text), "fg": colour(f.color, theme) if f.color is not None else None,
                     "fmt": x.number_format}
            span, rows = bc - c + 1, br - r + 1
            text = display(x.value, x.number_format)
            if (isinstance(x.value, str) and not al.wrap_text and anchor == "w" and (r, c) not in merged):
                # Excel lets unwrapped text run on over the empty cells to its right (cells without a fill or a
                # side line of their own; a top / bottom rule like this cell's is kept)
                need = len(text) * ((f.sz or 10) / 10) * 1.1
                have, cc = widths[c][0], c + 1
                side = lambda cell, s: (getattr(cell.border, s).style if getattr(cell.border, s) is not None else None)
                while (need > have and cc <= c1 and (r, cc) not in covered and (r, cc) not in merged
                       and cc not in hidden_cols and "r" not in sides):
                    nxt = ws.cell(row=r, column=cc)
                    if (nxt.value is not None or (nxt.fill is not None and nxt.fill.fill_type == "solid")
                            or side(nxt, "left") or side(nxt, "right")
                            or WEIGHT.get(side(nxt, "top")) != sides.get("t")
                            or WEIGHT.get(side(nxt, "bottom")) != sides.get("b")):
                        break
                    have += widths[cc][0]
                    covered.add((r, cc))
                    span, cc = span + 1, cc + 1
                bc = c + span - 1
            span -= sum(1 for cc in range(c + 1, bc + 1) if cc in hidden_cols)
            boxes.append(Placed(r - r0, sum(1 for cc in range(c0, c) if cc not in hidden_cols),
                                Cell(text, key=edit.get(coord), edit=coord in edit, span=span, kind="value",
                                     anchor=anchor, style=style), rows))
    cols = [c for c in range(c0, c1 + 1) if c not in hidden_cols]
    return Form(cols=len(cols), rows=r1 - r0 + 1, boxes=boxes, widths=[widths[c][0] for c in cols],
                heights=heights, default_height=default_h, hidden_rows=tuple(hidden_rows), font_size=10,
                font_name="Arial", indent=0, valign="bottom", wrap=False, line_color="000000")
