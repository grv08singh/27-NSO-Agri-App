"""8.4 Charts (README Module 8.4): one line chart per crop of the season — the 5-year trend of the yield rate under
ICS (Pooled; Combined for cotton) and CES, read from sheet Annex-XXV of Annexures.xlsx (8.3), drawn as in
test-data/12_Charts/08 Charts - Color.docx: title 'CHART – V(a) / TREND OF YIELD RATES UNDER ICS & CES <first> to
<last> / CROP: <name>', ICS circles (blue) and CES triangles (orange), values on the points, legend at the bottom,
y axis 'Yield Rate (Kg./Hect.)', a note under the chart for the years without CES.

Saved: Charts.xlsx, sheet Chart-V — per crop a block with the title, the chart and its small data table."""
from __future__ import annotations

import re
import string
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.marker import Marker
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.worksheet.pagebreak import Break

from krishi_soft.core import paths
from krishi_soft.core.codes import clean
from krishi_soft.modules.m08_status_report import inputs
from krishi_soft.modules.m08_status_report.report import (YEARS, YIELD_BLOCKS, YIELD_SHEET, YIELD_SIDES, _save)

SHEET = "Chart-V"
BLOCK_ROWS = 26                                  # rows per crop block (one printed page each)
ICS_COLOUR, CES_COLOUR = "4472C4", "ED7D31"      # Office accent 1 / accent 2, as the reference charts
_YEAR = re.compile(r"(\d{4}-\d{2})\s*$")


@dataclass
class CropTrend:
    name: str
    years: list[str]                              # oldest first
    ics: list[float | None]
    ces: list[float | None]


@dataclass
class ChartsResult:
    path: Path
    trends: list[CropTrend]
    warnings: list[str] = field(default_factory=list)


def _num(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def read_trends(path: Path) -> list[CropTrend]:
    """The Pooled rows of Annex-XXV: per crop, ICS and CES yield of the 5 years (oldest first)."""
    ws = load_workbook(path, data_only=True)[YIELD_SHEET]
    heads = []                                   # year labels, k = 0 (selected year) .. 4
    for k in range(YEARS):
        cell = ws.cell(row=YIELD_BLOCKS[k // 2] - 1, column=YIELD_SIDES[k % 2]).value
        m = _YEAR.search(clean(cell))
        heads.append(m.group(1) if m else "")
    out = []
    for i in range(inputs.MAX_CROPS):
        label = clean(ws.cell(row=YIELD_BLOCKS[0] + 3 * i, column=1).value)
        if not label:
            continue
        name = label.split("\n")[-1].strip() or label
        ics, ces = [], []
        for k in range(YEARS):
            pooled = YIELD_BLOCKS[k // 2] + 3 * i + 2
            c0 = YIELD_SIDES[k % 2]
            ics.append(_num(ws.cell(row=pooled, column=c0).value))
            ces.append(_num(ws.cell(row=pooled - 2, column=c0 + 2).value))         # merged over the crop's rows
        out.append(CropTrend(name, heads[::-1], ics[::-1], ces[::-1]))
    return out


def _letter(i: int) -> str:
    return string.ascii_lowercase[i] if i < 26 else f"{i + 1}"


def write_charts(trends: list[CropTrend], target: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    thin = Side(style="thin")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    ws.column_dimensions["A"].width = 2
    for col, w in (("L", 11), ("M", 11), ("N", 11)):
        ws.column_dimensions[col].width = w
    for n, t in enumerate(trends):
        top = 1 + n * BLOCK_ROWS
        first, last = t.years[0], t.years[-1]
        ws.cell(row=top, column=2, value=f"CHART – V({_letter(n)})").font = Font(bold=True, size=12)
        ws.cell(row=top + 1, column=2,
                value=f"TREND OF YIELD RATES UNDER ICS & CES {first} to {last}").font = Font(bold=True, size=12)
        ws.cell(row=top + 2, column=2, value=f"CROP: {t.name}").font = Font(bold=True, size=12)
        # data table (L:N) the chart reads
        for j, head in enumerate(("YEAR", "ICS", "CES")):
            c = ws.cell(row=top + 4, column=12 + j, value=head)
            c.font, c.border, c.alignment = Font(bold=True), box, Alignment(horizontal="center")
        for k, y in enumerate(t.years):
            r = top + 5 + k
            for j, v in enumerate((y, t.ics[k], t.ces[k])):
                c = ws.cell(row=r, column=12 + j, value=v)
                c.border = box
                if j:
                    c.number_format = "0"
        chart = LineChart()
        chart.title = None
        chart.y_axis.title = "Yield Rate (Kg./Hect.)"
        chart.y_axis.majorGridlines = None
        chart.legend.position = "b"
        chart.legend.overlay = False
        chart.height, chart.width = 9.5, 17
        data = Reference(ws, min_col=13, max_col=14, min_row=top + 4, max_row=top + 4 + len(t.years))
        cats = Reference(ws, min_col=12, min_row=top + 5, max_row=top + 4 + len(t.years))
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        for s, symbol, colour, place in zip(chart.series, ("circle", "triangle"), (ICS_COLOUR, CES_COLOUR), ("t", "b")):
            s.marker = Marker(symbol=symbol, size=7)
            s.marker.graphicalProperties.solidFill = colour
            s.marker.graphicalProperties.line.solidFill = colour
            s.graphicalProperties.line.solidFill = colour
            s.graphicalProperties.line.width = 22000
            s.smooth = False
            s.dLbls = DataLabelList()
            s.dLbls.showVal = True
            for flag in ("showSerName", "showCatName", "showLegendKey", "showPercent"):
                setattr(s.dLbls, flag, False)
            s.dLbls.position = place                    # ICS values above the points, CES below
        chart.x_axis.delete = False
        chart.y_axis.delete = False
        chart.y_axis.title.overlay = False
        chart.x_axis.tickLblPos = "low"
        ws.add_chart(chart, f"B{top + 4}")
        missing = [y for y, v in zip(t.years, t.ces) if v is None]
        if missing:
            ws.cell(row=top + 23, column=2,
                    value=f"Note: CES Data Not Received for {', '.join(missing)}.").font = Font(italic=True)
        if n:
            ws.row_breaks.append(Break(id=top - 1))
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return _save(wb, target)


def generate(state: str, year: str, season: str) -> ChartsResult:
    ctx = inputs.context(state, year, season)
    source = paths.annexures_file(state, year, ctx.season_name)
    if not source.exists():
        raise ValueError(f"No Annexures.xlsx for {ctx.season_name} {year} — run 8.3 Annexures first")
    trends = read_trends(source)
    warnings = []
    shown = [t for t in trends if any(v is not None for v in t.ics + t.ces)]
    if not shown:
        warnings.append(f"{YIELD_SHEET} has no ICS or CES yields — the charts are empty (run 7.3 for the crops).")
        shown = trends
    elif len(shown) < len(trends):
        skipped = [t.name for t in trends if t not in shown]
        warnings.append(f"No chart for {', '.join(skipped)}: no ICS or CES yield in the 5 years.")
    path = write_charts(shown, paths.charts_file(state, year, ctx.season_name))
    return ChartsResult(path, shown, warnings)
