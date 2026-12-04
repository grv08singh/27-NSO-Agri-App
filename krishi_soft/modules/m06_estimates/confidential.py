"""6.5 Confidential Sheet — service (no tkinter). README §6, Module 6.5.

Port of sheet conf('P) of test-data/04_estimate/T-test and Confidential/double-fold T-test/02 State.xlsx, same
formulas and layout (columns B–W, rows 3–29 of the sheet): one row per agency केन्द्रीय / राज्य / एकीकृत with
(2) current yield (% S.E.), (3) previous-year yield (% S.E. = ROUND(√V·100/Y, 1) for Central, 2 for State and
Pooled, as the sheet), (4) GCES yield (% S.E.) of the reference year, (5) = ((2) − (3))·100/(3) and
(6) = ((2) − (4))·100/(4) with * when the 6.4 test is significant, (7) planned, (8) analysed (Pooled = Central +
State), (9) = (8)·100/(7). Remarks (2) and (3) are typed on the page and kept in All_Crops.csv.
Input: All_Crops.csv of this year (6.4 estimates) and of the previous year; CES from 6.3 (this year or the latest
of the 5 years before).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

from krishi_soft.core import office, paths
from krishi_soft.core.cells import Cell, Form, Placed
from krishi_soft.core.codes import clean
from krishi_soft.core.years import shift_label
from krishi_soft.modules.m06_estimates import done, excel, store
from krishi_soft.modules.m06_estimates.info import SHEET_ORDER
from krishi_soft.modules.m06_estimates.selection import crop_groups
from krishi_soft.modules.m06_estimates.ttest import xround

SHEET = "Confidential"
OLD_SHEET = "Confidential Sheet"                 # name before 2026-11-29, dropped on save
AGENCIES = ["Central", "State", "Pooled"]
AGENCY_NAMES = {"Central": "केन्द्रीय", "State": "राज्य", "Pooled": "एकीकृत"}
PREV_SE_PLACES = {"Central": 1, "State": 2, "Pooled": 2}          # ROUND(…,1) in J14, ROUND(…,2) in J16, J18
REMARK_KEYS = {"REASONS": "CONF_REASONS", "REMARKS": "CONF_REMARKS"}    # entry box -> All_Crops.csv column
# columns A..W of the sheet (characters; A is the left margin) and row heights (points); other rows 24 pt
WIDTHS = [9.11, 10.66, 2.0, 12.44, 2.33, 7.44, 1.66, 12.44, 1.66, 7.44, 1.66, 12.44, 1.66, 7.44, 1.66, 1.0, 10.66, 1.66,
          10.11, 1.66, 10.11, 8.89, 14.11]
PAGE = {"orientation": "landscape", "scale": 90, "center": True, "view": "pageBreakPreview", "zoom": 85,
        "margins": {"left": 0, "right": 0, "top": 0, "bottom": 0, "header": 0.511811023622047,
                    "footer": 0.511811023622047}}                       # conf('P) page set-up and view
HEIGHTS = {6: 24.6, 7: 3.6, 12: 24.6, 13: 24.6, 14: 18, 15: 18, 16: 18, 17: 18, 18: 18.6, 19: 18.6, 22: 24, 23: 24,
           24: 24.6}
TEXT = {
    "office": "राष्ट्रीय सांख्यिकी कार्यालय (क्षे.सं.प्र.)", "confidential": "गोपनीय",
    "hq": "कृषि सांख्यिकी मुख्यालय, फरीदाबाद",
    "scheme": "फसल सांख्यिकी सुधार योजना के अंतर्गत फसल कटाई प्रयोग के प्रतिदर्श जांच पर आधारित अनुमानित उपज दर",
    "agency": "एजेंसी", "yield": "अनुमानित औसत उपज (कि.ग्राम/हैकटेयर) प्रतिदर्श जांच के अनुसार",
    "pct_diff": "प्रतिशत अंतर", "expts": "प्रयोगों की संख्या", "pct": "प्रतिशत", "year": "वर्ष",
    "planned": "नियोजित", "analysed": "विश्लेषित", "response": "प्रत्युत्तर", "current": "चालू वर्ष",
    "previous": "पिछला वर्ष", "for": "के लिए", "gces": "जी.सी.ई.एस.",
    "note_h": "टिप्पणी:", "note": "स्तम्भ (2), (3) तथा (4) में कोष्ठक के आंकडे़ मानक त्रुटि को दर्शाते हैं ।",
    "remarks_h": "अभ्युक्तिः", "remark1": "(1) स्तम्भ (5) तथा (6) में तारा (*) का चिन्ह संकेत करता है कि अन्तर गण्य है ।",
    "remark2": "(2) पिछले वर्ष की तुलना में विचलन के कारण, यदि कोई है :", "remark3": "(3) अन्य अभ्युक्तियां :",
    "file": "टी-14011 /", "date": "दिनांक :", "director": "निदेशक / उप निदेशक", "copy": "प्रतिलिपि सूचनार्थ : -",
    "copy1": "समन्वय एवं प्रशिक्षण एकक, रा.सां.का.(क्षे.सं.प्र.) फरीदाबाद ।",
}


def _f(v) -> float | None:
    try:
        f = float(clean(v))
        return None if math.isnan(f) else f
    except (ValueError, TypeError):
        return None


def _fmt(v, places: int | None = None) -> str:
    """A number as the sheet shows it: whole numbers plain, else with the cell's decimals."""
    if v is None:
        return ""
    if places is None:
        return str(int(v)) if float(v).is_integer() else f"{v:.2f}"
    return f"{v:.{places}f}"


@dataclass
class ConfidentialResult:
    state: str
    year: str
    season: str
    season_name: str
    crop_cd: str
    crop_nm: str
    rows: dict[str, dict]                         # agency -> the sheet's values (None = blank)
    ces_year: str
    remarks: dict[str, str]                       # REASONS / REMARKS as saved
    warnings: list[str] = field(default_factory=list)
    workbook: Path | None = None

    @property
    def previous_year(self) -> str:
        return shift_label(self.year, -1)


def crop_nm_of(state: str, year: str, season: str, crop_cd: str) -> str:
    groups = {cd: nm for cd, nm, _codes in crop_groups(state, year, season)}
    if crop_cd not in groups:
        raise ValueError(f"Crop {crop_cd} is not in the Master List of season {season}")
    return groups[crop_cd]


def ready(state: str, year: str, season: str, season_name: str, crop_cd: str) -> bool:
    """True when 6.4 has saved estimates for this crop (the button is enabled only then). Yields typed in 6.3 / 7.3
    (SOURCE 'entered in …') do not count (F51)."""
    try:
        crop_nm_of(state, year, season, crop_cd)
    except ValueError:
        return False
    rows = store.crop_rows(store.all_crops(state, year, season_name), season, crop_cd)
    if rows.empty:
        return False
    computed = rows[~rows["SOURCE"].map(clean).str.startswith("entered")] if "SOURCE" in rows else rows
    return computed["YIELD"].map(lambda v: _f(v) is not None).any()


# ---------------------------------------------------------------- the sheet's formulas
def agency_row(agency: str, e: dict, p: dict, cy: float | None, cse: float | None) -> dict:
    """One row of conf('P) from this year's estimate row e and the previous year's row p (All_Crops.csv)."""
    y = _f(e.get("YIELD"))
    py, pv = _f(p.get("YIELD")), _f(p.get("VARIANCE"))
    if pv is None and py is not None and _f(p.get("PCT_SE")) is not None:
        pv = (py * _f(p.get("PCT_SE")) / 100) ** 2                        # typed in 6.3 as yield(%SE)
    pse = xround(math.sqrt(pv) * 100 / py, PREV_SE_PLACES[agency]) if py and pv is not None and pv >= 0 else None
    star = lambda sig: "*" if y is not None and clean(sig) == "Significant" else ""   # R14, T14
    return {"yield": y, "pct_se": _f(e.get("PCT_SE")), "prev": py, "prev_se": pse, "ces": cy, "ces_se": cse,
            "d_prev": (y - py) * 100 / py if y is not None and py else None,             # Q14
            "d_ces": (y - cy) * 100 / cy if y is not None and cy else None,              # S14
            "star_prev": star(e.get("SIG_PREV")), "star_ces": star(e.get("SIG_CES")),
            "planned": _f(e.get("PLANNED")), "analysed": _f(e.get("ANALYSED"))}


def finish(rows: dict[str, dict]) -> None:
    """U18 = U14 + U16, V18 = V14 + V16; W = V * 100 / U."""
    c, s, pool = rows["Central"], rows["State"], rows["Pooled"]
    if c["planned"] is not None and s["planned"] is not None:
        pool["planned"], pool["analysed"] = c["planned"] + s["planned"], (c["analysed"] or 0) + (s["analysed"] or 0)
    for r in rows.values():
        r["response"] = r["analysed"] * 100 / r["planned"] if r["planned"] and r["analysed"] is not None else None


def compute(state: str, year: str, season: str, season_name: str, crop_cd: str) -> ConfidentialResult:
    crop_nm = crop_nm_of(state, year, season, crop_cd)
    if not ready(state, year, season, season_name, crop_cd):
        raise ValueError(f"No T-test results for {crop_nm} — complete 6.4 T-test first")
    cur = store.all_crops(state, year, season_name)
    prev_year = shift_label(year, -1)
    prev = store.all_crops(state, prev_year, season_name)
    ces_y, ces_se, ces_year = store.latest_ces(state, year, season, season_name, crop_cd)
    cy, cse = _f(ces_y), _f(ces_se)
    warnings, rows = [], {}
    for agency in AGENCIES:
        e = store.crop_row(cur, season, crop_cd, agency)
        p = store.crop_row(prev, season, crop_cd, agency)
        rows[agency] = agency_row(agency, e, p, cy, cse)
        if rows[agency]["yield"] is None:
            warnings.append(f"No {agency} estimate from 6.4")
        elif rows[agency]["prev"] is None:
            warnings.append(f"No previous-year ({prev_year}) {agency} estimate — type its ICS yield (with SE%) "
                            "in 6.3 for that sample")
    finish(rows)
    if not cy:
        warnings.append("No CES yield in 6.3 Information Accompanying (this year or the 5 years before) — CES "
                        "columns are empty")
    saved = store.crop_rows(cur, season, crop_cd)
    remarks = {}
    for key, col in REMARK_KEYS.items():
        vals = [clean(x) for x in saved[col]] if col in saved.columns else []
        remarks[key] = next((x for x in vals if x), "")
    return ConfidentialResult(state, year, season, season_name, crop_cd, crop_nm, rows, ces_year, remarks, warnings)


# ---------------------------------------------------------------- the sheet (screen and Excel)
def layout(res: ConfidentialResult, v: dict | None = None) -> Form:
    """conf('P) box by box at the sheet's own addresses (column A = 0, row 1 = 0): the cells, Mangal 11 / 16,
    top-aligned, no wrapping, medium rules (thin under D8), print area B3:W29, scale 90 %, no margins, centred,
    Page Break Preview at 85 %."""
    v = dict(res.remarks) if v is None else v
    boxes: list[Placed] = []
    B, C, D, E, F, G, H, I, J, K, L, M, N, O, P, Q, R, S, T, U, V, W = range(1, 23)

    def put(row: int, col: int, span: int, text, kind: str = "plain", rows: int = 1, anchor: str = "center",
            style: dict | None = None, key: str | None = None, edit: bool = False) -> None:
        boxes.append(Placed(row - 1, col, Cell("" if text is None else str(text), key=key, edit=edit, span=span,
                                               kind=kind, anchor=anchor, style=style), rows))

    line = {"border": "bottom", "weight": "medium"}
    put(3, H, 10, TEXT["office"]), put(3, V, 1, TEXT["confidential"], anchor="w")
    put(4, H, 10, TEXT["hq"])
    put(5, B, 22, TEXT["scheme"])
    for col, span, text, anchor in ((B, 1, "राज्य:", "e"), (C, 7, res.state, "w"), (J, 1, "वर्ष:", "e"),
                                    (K, 6, res.year, "w"), (Q, 1, "मौसम:", "e"), (R, 4, res.season_name, "w"),
                                    (V, 1, "फसल:", "e"), (W, 1, res.crop_nm, "w")):
        put(6, col, span, text, anchor=anchor, style=line)
    put(8, B, 2, TEXT["agency"], rows=5, style=line)
    put(8, D, 12, TEXT["yield"], style={"border": "bottom"})              # thin, as D8
    put(8, Q, 3, TEXT["pct_diff"]), put(8, U, 2, TEXT["expts"]), put(8, W, 1, TEXT["pct"])
    put(9, L, 1, TEXT["year"])
    put(9, Q, 1, "(2) − (3)", style={"border": "bottom"}), put(10, Q, 1, "(3)")
    put(9, S, 1, "(2) − (4)", style={"border": "bottom"}), put(10, S, 1, "(4)")
    put(9, U, 1, TEXT["planned"]), put(9, V, 1, TEXT["analysed"]), put(9, W, 1, TEXT["response"])
    put(10, D, 1, TEXT["current"]), put(10, H, 1, TEXT["previous"]), put(10, L, 1, res.ces_year)
    put(11, D, 1, res.year), put(11, H, 1, res.previous_year), put(11, L, 1, TEXT["for"])
    put(11, Q, 1, "x 100"), put(11, S, 1, "x 100")
    put(12, D, 8, "", style=line), put(12, L, 1, TEXT["gces"], style=line), put(12, M, 11, "", style=line)
    tb = {"border": "tb", "weight": "medium"}
    for col, span, text in ((B, 2, "(1)"), (D, 1, "(2)"), (E, 3, ""), (H, 1, "(3)"), (I, 3, ""), (L, 1, "(4)"),
                            (M, 4, ""), (Q, 1, "(5)"), (R, 1, ""), (S, 1, "(6)"), (T, 1, ""), (U, 1, "(7)"),
                            (V, 1, "(8)"), (W, 1, "(9)")):
        put(13, col, span, text, style=tb)
    for row, agency in ((14, "Central"), (16, "State"), (18, "Pooled")):
        r = res.rows[agency]
        last = agency == "Pooled"
        st = lambda fmt=None: {"bold": True, "border": "bottom" if last else "none", "weight": "medium",
                               **({"fmt": fmt} if fmt else {})}
        put(row, B, 2, AGENCY_NAMES[agency], rows=2, style={"size": 5, "border": "bottom" if last else "none",
                                                            "weight": "medium"})
        cells = [(D, _fmt(r["yield"]), None), (E, "(", None), (F, _fmt(r["pct_se"], 2), "0.00"), (G, ")", None),
                 (H, _fmt(r["prev"]), None), (I, "(", None), (J, _fmt(r["prev_se"], 2), "0.00"), (K, ")", None),
                 (L, _fmt(r["ces"]), None), (M, "(", None), (N, _fmt(r["ces_se"], 2), "0.00"), (O, ")", None),
                 (P, "", None), (Q, _fmt(r["d_prev"], 2), "0.00"), (R, r["star_prev"], None),
                 (S, _fmt(r["d_ces"], 2), "0.00"), (T, r["star_ces"], None), (U, _fmt(r["planned"]), None),
                 (V, _fmt(r["analysed"]), None), (W, _fmt(r["response"], 1), "0.0")]
        for col, text, fmt in cells:
            put(row, col, 1, text, rows=2, style=st(fmt))
    put(20, B, 1, TEXT["note_h"], anchor="w"), put(20, C, 21, TEXT["note"], anchor="w")
    put(21, B, 1, TEXT["remarks_h"], anchor="w"), put(21, C, 21, TEXT["remark1"], anchor="w")
    put(22, C, 9, TEXT["remark2"], anchor="w")
    put(22, L, 12, v.get("REASONS", ""), key="REASONS", edit=True, anchor="w", style={"fill": None, "border": "bottom"})
    put(23, C, 9, TEXT["remark3"], anchor="w")
    put(23, L, 12, v.get("REMARKS", ""), key="REMARKS", edit=True, anchor="w", style={"fill": None, "border": "bottom"})
    put(24, B, 2, TEXT["file"], anchor="e"), put(24, D, 1, res.state, style=line)
    put(24, E, 11, f"/ प्राक्क. / {res.crop_nm} / {res.year} / कृ.सां.", anchor="w")
    put(24, U, 1, TEXT["date"])
    put(27, V, 2, TEXT["director"], anchor="w")
    put(28, B, 5, TEXT["copy"], anchor="w")
    put(29, B, 1, "1.", anchor="e"), put(29, C, 14, TEXT["copy1"], anchor="w")
    return Form(cols=23, rows=29, boxes=boxes, widths=WIDTHS, heights={r - 1: h for r, h in HEIGHTS.items()},
                default_height=24, font_size=11, indent=0, font_name="Mangal", valign="top", wrap=False,
                line_color="000000", print_area="B3:W29", page=PAGE)


def save(res: ConfidentialResult, v: dict[str, str]) -> Path:
    """Remarks into All_Crops.csv (every estimate row of the crop) and the sheet, first in the crop workbook."""
    v = {k: clean(v.get(k, "")) for k in REMARK_KEYS}
    rows = store.crop_rows(store.all_crops(res.state, res.year, res.season_name), res.season, res.crop_cd)
    store.update_crop_rows(res.state, res.year, res.season_name, [
        {"SEASON_CODE": res.season, "CROP_CD": res.crop_cd, "SAMPLE": s, **{REMARK_KEYS[k]: x for k, x in v.items()}}
        for s in rows["SAMPLE"]])
    res.remarks = v
    res.workbook = excel.write_sheets(
        paths.crop_workbook_file(res.state, res.year, res.season_name, res.crop_cd, res.crop_nm),
        {SHEET: [("form", layout(res, v))]}, order=SHEET_ORDER, drop=[OLD_SHEET])
    done.mark_confidential(res.state, res.year, res.season, res.season_name, res.crop_cd, res.workbook, SHEET)  # F47
    return res.workbook


def save_pdf(res: ConfidentialResult) -> Path:
    """Every sheet of the crop workbook, first to last, into <Crop_cd>_<Season Name>_<Crop_Nm>.pdf (Excel)."""
    book = paths.crop_workbook_file(res.state, res.year, res.season_name, res.crop_cd, res.crop_nm)
    return office.excel_to_pdf(book, paths.crop_pdf_file(res.state, res.year, res.season_name, res.crop_cd,
                                                         res.crop_nm))


def generate(state: str, year: str, season: str, season_name: str, crop_cd: str) -> ConfidentialResult:
    """Compute and write the sheet with the remarks saved earlier."""
    res = compute(state, year, season, season_name, crop_cd)
    save(res, res.remarks)
    return res
