"""6.3 Information Accompanying — service (no tkinter). README §6, Module 6.3.

Port of the Access form `injformation accompaying`, laid out box by box as its print test-data/04_estimate/IA.pdf
(`layout()` -> core.cells.Form: the screen draws it with ui.form_grid.FormSheet, the Excel sheet is written from
it with merged cells). Current year = the form's DCounts on tables `estimate` / `estimate1`; previous year and
the 5-year table come from the All_Crops.csv of those years and stay editable; on Save the typed values go back
to those files (previous-year counts, CES yield / % S.E.) and the current year's row is written.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from krishi_soft.core import paths
from krishi_soft.core.cells import Cell, Form, Placed
from krishi_soft.core.codes import clean
from krishi_soft.core.years import shift_label
from krishi_soft.modules.m06_estimates import data, done, excel, store
from krishi_soft.modules.m06_estimates.selection import SAMPLE_NAMES, crop_groups, state_code

IA_SHEET = "IA"
# first sheets of <Crop_cd>_<Season_Nm>_<Crop_Nm>.xlsx; the 6.2 sheets follow (prepare.sheet_order)
SHEET_ORDER = ["Confidential", "IA", "T-test Pooled", "T-test Central", "T-test State"]
OLD_IA_SHEET = "Information Accompanying"          # name before 2026-11-29, dropped when IA is written
ESTIMATE_SAMPLES = ["Central", "State", "Pooled"]

RECEIPT = [("PLANNED", "PLANNED"), ("ANALYSED", "ANALYSED"), ("MISSED", "MISSED"), ("LOST", "LOST"),
           ("REJECTED", "REJECTED"), ("NR", "NOT RECEIVED")]
# (code, caption, Access DCount limit "NETWEIGHT < limit"; the last bin is NETWEIGHT > 25000)
BINS = [("B0_1000", "(0-1000)", 1001), ("B1001_5000", "(1001-5000)", 5001), ("B5001_10000", "(5001-10000)", 10001),
        ("B10001_15000", "(10001-15000)", 15001), ("B15001_20000", "(15001-20000)", 20001),
        ("B20001_25000", "(20001-25000)", 25001), ("B_ABOVE_25000", "(above 25000)", None)]
ANCILLARY = [("IRR", "IRR", "IFAPPLIED"), ("HY", "HY", "SEEDTYPE"), ("FERT", "FERTILISER", "FERTAPPLIED"),
             ("MANURE", "MANURE", "MANRAPPLIED"), ("PEST", "PESTICIDES", "PESTAPPLIED")]
CONDITION = [("GOOD", "GOOD", "1"), ("NORMAL", "NORMAL", "2"), ("BELOW_NORMAL", "BELOW NORMAL", "3"),
             ("DAMAGED", "DAMAGED", "4")]
REASONS = [("HEAVY_RAIN", "HEAVY RAIN", "1"), ("FLOOD", "FLOOD", "2"), ("DROUGHT", "DROUGHT", "3"),
           ("PESTS", "PESTS", "4"), ("OTHERS", "OTHER(SPECIFY)", "9")]
COUNT_FIELDS = ([c for c, _ in RECEIPT] + [b[0] for b in BINS] + [a[0] for a in ANCILLARY] + [c[0] for c in CONDITION]
                + [r[0] for r in REASONS])
PREV_EDIT = ["ANALYSED", "MISSED", "LOST", "REJECTED", "NR"] + COUNT_FIELDS[len(RECEIPT):]   # PLANNED is a sum
IA_PREFIX = "IA_"                                  # All_Crops.csv column of a count: IA_PLANNED, IA_GOOD ...
HEADER = {"H:YEAR": "YEAR", "H:STATE": "STATE", "H:CROP": "CROP", "H:SEASON": "SEASON", "H:SAMPLE": "SAMPLE",
          "PREPARED_BY": "PREPARED BY"}
DATES = {"DUE_DATE": "DUE DATE", "SUBMISSION_DATE": "DATE OF SUBMISSION"}
FIVE = [(f"YE{i}", f"IY{i}", f"CY{i}") for i in range(1, 6)]          # year, ICS, CES of the 5-year table
SECTION_TITLES = {"receipt": "DETAILS OF RECEIPT OF SCHEDULES",
                  "bins": "DISTRIBUTION OF GREEN 'YIELD RATE' IN 1000 GRAMS PER PLOT",
                  "five": "DETAILS ON YIELD RATE KG/H", "ancillary": "ANCILLARY INFORMATION",
                  "condition": "CROP CONDITION", "reasons": "REASONS FOR CROP DAMAGE/BELOW NORMAL"}
TITLE = "INFORMATION ACCOMPANYING"
ID_LABEL = "ID[State_Year_Season_Sample_CropCode(2-digit)]"
FOOTER = "NSO (FOD), AGRICULTURAL STATISTICS WING"
NA = "NA"                                           # data not available for that year (5-year table)
NA_WORDS = {"NA", "N.A.", "N.A", "N/A"}
YEAR_RE = re.compile(r"^\d{4}-\d{2}$")
WITH_SE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(?:\(\s*(\d+(?:\.\d+)?)\s*\)?)?\s*$")


@dataclass
class IAData:
    state: str
    year: str
    season: str
    season_name: str
    crop_cd: str
    crop_nm: str
    crops: list[str]
    samples: tuple[str, ...]
    current: dict[str, int]                       # COUNT_FIELDS + ANALYSED_ALL (harvested incl. rejected)
    previous: dict[str, str]                      # COUNT_FIELDS -> text ('' = unknown)
    previous_found: bool                          # previous year's All_Crops.csv row has the counts
    five: list[dict]                              # YEAR, ICS "1000(5.20)", CES "987(2.93)" as read
    fields: dict[str, str]                        # HEADER + DATES as read / pre-filled
    state_code: str = ""
    warnings: list[str] = field(default_factory=list)
    saved: bool = False                           # this year's IA already in All_Crops.csv (T-test may follow)

    @property
    def sample(self) -> str:                      # SAMPLE of the All_Crops.csv row
        return SAMPLE_NAMES.get(self.samples[0], self.samples[0]) if len(self.samples) == 1 else "Pooled"

    @property
    def sample_label(self) -> str:
        return "+".join(SAMPLE_NAMES.get(s, s) for s in self.samples)

    @property
    def sample_name(self) -> str:                 # as on the Access form
        return self.sample.upper()

    @property
    def sample_code(self) -> str:
        return store.SAMPLE_CODES.get(self.sample, self.sample)

    @property
    def previous_year(self) -> str:
        return shift_label(self.year, -1)

    @property
    def id(self) -> str:
        """ID[State_Year_Season_Sample_CropCode(2-digit)], e.g. 33_2025-26_1_3_03."""
        return store.make_id(self.state_code, self.year, self.season, self.sample_code, self.crop_cd)


# ---------------------------------------------------------------- numbers
def _f(v) -> float | None:
    try:
        f = float(clean(v))
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _show(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def _pct(n, d, places: int) -> float | None:
    """Access Round(n*100/d, places); None where Access shows an error (blank or zero)."""
    n, d = _f(n), _f(d)
    if n is None or not d:
        return None
    return round(n * 100 / d, places)


def _cum(values: list) -> list:
    out, s = [], 0.0
    for v in values:
        if v is None:
            out.append(None)
            continue
        s += v
        out.append(round(s, 2))
    return out


def with_se(y, se) -> str:
    """Yield and % S.E. as one box: 1000(5.20); the yield alone when the % S.E. is missing."""
    if clean(y).upper() in NA_WORDS:
        return NA
    yf, sf = _f(y), _f(se)
    if yf is None:
        return ""
    return _show(yf) if sf is None else f"{_show(yf)}({sf:.2f})"


def parse_with_se(text: str) -> tuple[str, str]:
    """'1521(3.91)' -> ('1521', '3.91'); '1521' -> ('1521', ''); 'NA' -> ('NA', 'NA'); '' -> ('', '').
    ValueError otherwise."""
    text = clean(text)
    if not text:
        return "", ""
    if text.upper() in NA_WORDS:
        return NA, NA
    m = WITH_SE_RE.match(text)
    if not m:
        raise ValueError(text)
    return _show(float(m.group(1))), (_show(float(m.group(2))) if m.group(2) else "")


def variance_of(y, pct_se) -> float | None:
    """Variance from yield and % S.E.: (Y · %SE / 100)²."""
    y, p = _f(y), _f(pct_se)
    return None if y is None or p is None else round((y * p / 100) ** 2)


# ---------------------------------------------------------------- current year (Access DCounts)
def current_counts(exp: pd.DataFrame) -> dict[str, int]:
    """The form's current-year boxes. estimate = planned rows; estimate1 = harvested rows used (STAGIN 1)."""
    st, rej = exp["INSPSTATE"], exp["REJ"]
    h = data.harvested(exp)
    rejected = int((rej == "1").sum())
    out = {"PLANNED": len(exp),                                            # DCount("CROPCODE","estimate")
           "ANALYSED": len(h) - int((h["REJ"] == "1").sum()),            # INSPSTATE 1 minus rejected (Text52)
           "MISSED": int((st == "2").sum()), "LOST": int((st == "3").sum()), "REJECTED": rejected,
           "NR": int((st == "").sum()),                                  # IsNull(INSPSTATE): not received
           "ANALYSED_ALL": len(h)}                                       # Text204: INSPSTATE 1 in estimate1
    w = pd.to_numeric(h["NETWEIGHT"], errors="coerce")
    below = 0
    for code, _label, limit in BINS:
        if limit is None:
            out[code] = int((w > 25000).sum())
        else:
            n = int((w < limit).sum())
            out[code] = n - below
            below = n
    for code, _label, col in ANCILLARY:
        out[code] = int((h[col].map(clean) == "1").sum())
    for code, _label, v in CONDITION:
        out[code] = int((h["CROPCOND"].map(clean) == v).sum())
    for code, _label, v in REASONS:
        out[code] = int((h["AFF"].map(clean) == v).sum())
    return out


# ---------------------------------------------------------------- load
def five_row(state: str, year: str, season: str, season_name: str, crop_cd: str, sample: str) -> dict:
    """One line of DETAILS ON YIELD RATE: ICS = YIELD(PCT_SE) of the same estimate, CES = CES_yield(CES_%SE) of
    the crop, both from All_Crops.csv of `year`."""
    if not YEAR_RE.match(clean(year)):
        return {"YEAR": clean(year), "ICS": "", "CES": ""}
    df = store.all_crops(state, year, season_name)
    r = store.crop_row(df, season, crop_cd, sample)
    return {"YEAR": year, "ICS": with_se(r.get("YIELD"), r.get("PCT_SE")),
            "CES": with_se(*store.ces_of(df, season, crop_cd, sample))}


def _prepared_by(state: str, year: str, season: str, season_name: str, crop_cd: str, samples) -> str:
    """Prepared by of the 6.2 estimates of this crop and sample(s), latest first."""
    rows = store.load_estimate_rows(state, year, season_name)
    rows = rows[(rows["SEASON"] == season) & (rows["CROP_CD"] == crop_cd) & (rows["PREPARED_BY"].map(clean) != "")]
    own = rows[rows["SAMPLES"].isin(samples)]
    rows = own if len(own) else rows
    return clean(rows["PREPARED_BY"].iloc[-1]) if len(rows) else ""


def load(state: str, year: str, season: str, season_name: str, crop_cd: str, samples) -> IAData:
    groups = {cd: (nm, codes) for cd, nm, codes in crop_groups(state, year, season)}
    if crop_cd not in groups:
        raise ValueError(f"Crop {crop_cd} is not in the Master List of season {season}")
    crop_nm, crops = groups[crop_cd]
    samples = tuple(sorted({clean(s) for s in samples}))
    if not samples:
        raise ValueError("Select at least one sample")
    exp = data.experiments(state, year, season, samples, crops)
    data.require_validated(exp, f"{crop_cd} {crop_nm}")
    cur = current_counts(exp)
    sample = SAMPLE_NAMES.get(samples[0], samples[0]) if len(samples) == 1 else "Pooled"
    prev_year = shift_label(year, -1)
    prev_row = store.crop_row(store.all_crops(state, prev_year, season_name), season, crop_cd, sample)
    previous = {k: clean(prev_row.get(IA_PREFIX + k, "")) for k in COUNT_FIELDS}
    cur_row = store.crop_row(store.all_crops(state, year, season_name), season, crop_cd, sample)
    fields = {"H:YEAR": year, "H:STATE": state.upper(), "H:CROP": crop_nm, "H:SEASON": season_name,
              "H:SAMPLE": sample.upper(),
              "PREPARED_BY": clean(cur_row.get("PREPARED_BY", "")) or _prepared_by(state, year, season, season_name,
                                                                                     crop_cd, samples),
              **{k: clean(cur_row.get(k, "")) for k in DATES}}
    five = [five_row(state, shift_label(year, -i), season, season_name, crop_cd, sample) for i in range(1, 6)]
    found = any(previous.values())
    warnings = []
    if not found:
        warnings.append(f"No Information Accompanying saved for {prev_year} — type the previous-year values "
                        "(green boxes); they are saved for that year.")
    if not five[0]["ICS"]:
        warnings.append(f"No {sample} estimate for {prev_year} — type its ICS yield (with SE%), e.g. 1000(5.20); "
                        "the T-test needs it.")
    return IAData(state, year, season, season_name, crop_cd, crop_nm, crops, samples, cur, previous, found,
                  five, fields, state_code(state, year), warnings, saved=bool(clean(cur_row.get(IA_PREFIX + "PLANNED"))))


# ---------------------------------------------------------------- the form (entry values <-> layout)
def entry_values(ia: IAData) -> dict[str, str]:
    """Every data-entry box of the form: key -> text."""
    v = {f"P:{k}": clean(ia.previous.get(k, "")) for k in PREV_EDIT}
    for (ye, iy, cy), r in zip(FIVE, ia.five):
        v[ye], v[iy], v[cy] = r["YEAR"], r["ICS"], r["CES"]
    v.update(ia.fields)
    return v


def previous_of(v: dict) -> dict[str, str]:
    """Previous-year counts from the entry boxes; PLANNED = MISSED + LOST + REJECTED + NR + ANALYSED (Access)."""
    prev = {k: clean(v.get(f"P:{k}", "")) for k in PREV_EDIT}
    parts = [_f(prev[k]) for k in ("MISSED", "LOST", "REJECTED", "NR", "ANALYSED")]
    prev["PLANNED"] = _show(float(sum(parts))) if all(p is not None for p in parts) else ""
    return prev


def form_id(ia: IAData, v: dict) -> str:
    """The ID box, from the boxes YEAR, STATE, SEASON, SAMPLE, CROP as typed (names -> codes)."""
    def code(key: str, name: str, default: str, names: dict | None = None) -> str:
        text = clean(v.get(key, ""))
        if not text or text.upper() == name.upper():
            return default
        return (names or {}).get(text.upper(), text)
    return store.make_id(code("H:STATE", ia.state, ia.state_code), clean(v.get("H:YEAR", "")) or ia.year,
                         code("H:SEASON", ia.season_name, ia.season),
                         code("H:SAMPLE", ia.sample, ia.sample_code,
                              {k.upper(): c for k, c in store.SAMPLE_CODES.items()}),
                         code("H:CROP", ia.crop_nm, ia.crop_cd))


def layout(ia: IAData, v: dict | None = None) -> Form:
    """The form as on IA.pdf: boxes on a grid of 52 equal columns. Entry boxes carry their entry key;
    calculated boxes a key starting with 'c:' so the screen can refresh them while the user types."""
    v = entry_values(ia) if v is None else v
    cur, prev = ia.current, previous_of(v)
    boxes: list[Placed] = []

    def put(r: int, c: int, span: int, cell: Cell, rows: int = 1) -> None:
        cell.span = span
        boxes.append(Placed(r, c, cell, rows))

    E = lambda k, anchor="center": Cell(v.get(k, ""), key=k, edit=True, anchor=anchor)
    C = lambda k, x: Cell(_show(x), key=f"c:{k}")
    T = lambda x: Cell(_show(x))
    K = lambda x, kind="head", anchor="center": Cell(x, kind=kind, anchor=anchor)

    put(0, 10, 26, K(TITLE, "title"))

    # left: the estimate, then DETAILS ON YIELD RATE KG/H
    put(2, 0, 13, K("YIELD ESTIMATE WHILE SUBMITTING FOR APPROVAL FOR YEAR:", "label", "w"), rows=2)
    put(2, 13, 4, E("H:YEAR"), rows=2)
    put(4, 0, 2, K("STATE", "bold")), put(4, 2, 5, E("H:STATE")), put(4, 7, 3, K("CROP", "bold"))
    put(4, 10, 5, E("H:CROP"))
    put(5, 0, 3, K("SEASON", "bold")), put(5, 3, 4, E("H:SEASON")), put(5, 7, 3, K("SAMPLE", "plain"))
    put(5, 10, 5, E("H:SAMPLE"))
    put(6, 1, 4, K("PREPARED BY", "label")), put(6, 5, 7, E("PREPARED_BY"))
    put(8, 1, 9, K(SECTION_TITLES["five"], "label"))
    five_cols = [(0, 5), (5, 6), (11, 7)]
    for (c, s), h in zip(five_cols, ("Year(for 5 years)", "(i) ICS Yield (with SE%)", "(ii) CES Yield (with SE%)")):
        put(9, c, s, K(h))
    for i, keys in enumerate(FIVE):
        for (c, s), k in zip(five_cols, keys):
            put(10 + i, c, s, E(k))

    # right: receipt of schedules, distribution of green yield rate
    R = [20 + 4 * j for j in range(8)]
    put(2, 20, 32, K(SECTION_TITLES["receipt"], "section"))
    for c, h in zip(R, ["YEAR", "PLANNED", "ANALYSED", "%OF ANALYSED", "MISSED", "LOST", "REJECTED",
                        "NOT RECEIVED"]):
        put(3, c, 4, K(h))
    current = [K("CURRENT", anchor="w"), T(cur["PLANNED"]), T(cur["ANALYSED"]),
               T(_pct(cur["ANALYSED"], cur["PLANNED"], 0)), T(cur["MISSED"]), T(cur["LOST"]), T(cur["REJECTED"]),
               T(cur["NR"])]
    previous = [K("PREVIOUS", anchor="w"), C("P:PLANNED", prev["PLANNED"]), E("P:ANALYSED"),
                C("P:PCT", _pct(prev["ANALYSED"], prev["PLANNED"], 0)), E("P:MISSED"), E("P:LOST"),
                E("P:REJECTED"), E("P:NR")]
    for r, cells in ((4, current), (5, previous)):
        for c, cell in zip(R, cells):
            put(r, c, 4, cell)

    put(7, 20, 32, K(SECTION_TITLES["bins"], "section"))
    for c, h in zip(R, ["YEAR"] + [b[1] for b in BINS]):
        put(8, c, 4, K(h))
    cur_pct = [_pct(cur[b[0]], cur["ANALYSED"], 2) for b in BINS]
    prev_pct = [_pct(prev[b[0]], prev["ANALYSED"], 2) for b in BINS]
    bins = [("Current Expt.", [T(cur[b[0]]) for b in BINS]),
            ("%age", [T(x) for x in cur_pct]),
            ("cum. %", [T(x) for x in _cum(cur_pct)]),
            ("Previous Expt", [E(f"P:{b[0]}") for b in BINS]),
            ("%age", [C(f"P:PCT:{b[0]}", x) for b, x in zip(BINS, prev_pct)]),
            ("cum. %", [C(f"P:CUM:{b[0]}", x) for b, x in zip(BINS, _cum(prev_pct))])]
    for i, (label, cells) in enumerate(bins):
        for c, cell in zip(R, [K(label)] + cells):
            put(9 + i, c, 4, cell)

    # ancillary information
    A = [(0, 3), (3, 4), (7, 4), (11, 4), (15, 4), (19, 4), (23, 4), (27, 6)]
    put(16, 0, 33, K(SECTION_TITLES["ancillary"], "section"))
    for (c, s), h in zip(A, ["YEAR", "NO. and %age"] + [a[1] for a in ANCILLARY] + ["TOTAL NO. OF EXPTS."]):
        put(17, c, s, K(h))
    anc = {18: ([T(cur[a[0]]) for a in ANCILLARY] + [T(cur["ANALYSED_ALL"])]),
           19: [T(_pct(cur[a[0]], cur["ANALYSED_ALL"], 0)) for a in ANCILLARY],
           20: ([E(f"P:{a[0]}") for a in ANCILLARY] + [C("P:TOTAL", prev["ANALYSED"])]),
           21: [C(f"P:PCT:{a[0]}", _pct(prev[a[0]], prev["ANALYSED"], 0)) for a in ANCILLARY]}
    _year_rows(put, 18, A)
    for r, cells in anc.items():
        for (c, s), cell in zip(A[2:], cells):
            put(r, c, s, cell)

    # crop condition | reasons for crop damage / below normal
    Q = [(0, 3), (3, 4), (7, 5), (12, 5), (17, 5), (22, 4)]
    put(22, 0, 26, K(SECTION_TITLES["condition"], "section"))
    for (c, s), h in zip(Q, ["YEAR", "NO. and %age"] + [x[1] for x in CONDITION]):
        put(23, c, s, K(h))
    cond = {24: [T(cur[x[0]]) for x in CONDITION],
            25: [T(_pct(cur[x[0]], cur["ANALYSED"], 0)) for x in CONDITION],
            26: [E(f"P:{x[0]}") for x in CONDITION],
            27: [C(f"P:PCT:{x[0]}", _pct(prev[x[0]], prev["ANALYSED"], 0)) for x in CONDITION]}
    _year_rows(put, 24, Q)
    for r, cells in cond.items():
        for (c, s), cell in zip(Q[2:], cells):
            put(r, c, s, cell)

    W = [(30, 3), (33, 3), (36, 3), (39, 3), (42, 3), (45, 4)]
    put(22, 30, 19, K(SECTION_TITLES["reasons"], "section"))
    for (c, s), h in zip(W, ["YEAR"] + [x[1] for x in REASONS]):
        put(23, c, s, K(h))
    for r, label, cells in ((24, "CURRENT YEAR", [T(cur[x[0]]) for x in REASONS]),
                            (26, "PREVIOUS YEAR", [E(f"P:{x[0]}") for x in REASONS])):
        for (c, s), cell in zip(W, [K(label)] + cells):
            put(r, c, s, cell, rows=2)

    # dates, ID, footer
    put(28, 0, 6, K(DATES["DUE_DATE"], "label")), put(28, 6, 6, E("DUE_DATE"))
    put(29, 0, 6, K(DATES["SUBMISSION_DATE"], "label")), put(29, 6, 6, E("SUBMISSION_DATE"))
    put(28, 13, 13, K(ID_LABEL, "label")), put(28, 26, 8, Cell(form_id(ia, v), key="c:ID", kind="fill"))
    put(31, 1, 19, K(FOOTER, "footer"))
    return Form(cols=52, rows=32, boxes=boxes, heights={0: 28, 23: 32})


def _year_rows(put, r: int, cols) -> None:
    """CURRENT YEAR / PREVIOUS YEAR over two lines each, with ACTUAL NO. / PERCENTAGE beside them."""
    (c0, s0), (c1, s1) = cols[0], cols[1]
    for k, label in enumerate(("CURRENT YEAR", "PREVIOUS YEAR")):
        put(r + 2 * k, c0, s0, Cell(label, kind="head"), rows=2)
        put(r + 2 * k, c1, s1, Cell("ACTUAL NO.", kind="head", anchor="w"))
        put(r + 2 * k + 1, c1, s1, Cell("PERCENTAGE", kind="head", anchor="w"))


def computed(form: Form) -> dict[str, str]:
    """The calculated boxes of a layout: key -> text."""
    return {p.cell.key: p.cell.text for p in form.boxes if p.cell.key and p.cell.key.startswith("c:")}


def refetch_year(ia: IAData, year: str) -> tuple[str, str]:
    """ICS and CES boxes for a year typed in the 5-year table."""
    r = five_row(ia.state, year, ia.season, ia.season_name, ia.crop_cd, ia.sample)
    return r["ICS"], r["CES"]


# ---------------------------------------------------------------- save
def save(ia: IAData, v: dict[str, str]) -> Path:
    v = {k: clean(x) for k, x in v.items()}
    prev = previous_of(v)
    bad = [k for k in PREV_EDIT if prev[k] and _f(prev[k]) is None]
    if bad:
        raise ValueError("Previous-year values must be numbers: " + ", ".join(bad))
    five = []
    for i, (ye, iy, cy) in enumerate(FIVE):
        year = v.get(ye, "")
        if (v.get(iy) or v.get(cy)) and not YEAR_RE.match(year):
            raise ValueError(f"Year '{year}' (line {i + 1} of DETAILS ON YIELD RATE) must look like 2024-25")
        parsed = []
        for k, name in ((iy, "ICS"), (cy, "CES")):
            try:
                parsed.append(parse_with_se(v.get(k, "")))
            except ValueError:
                raise ValueError(f"{name} Yield (with SE%) of {year}: '{v.get(k)}' must look like 1000(5.20) or NA") from None
        five.append((year, *parsed))

    def base(year: str, sample: str | None = None) -> dict:
        s = sample or ia.sample
        code = store.SAMPLE_CODES.get(s, s)
        return {"ID": store.make_id(ia.state_code, year, ia.season, code, ia.crop_cd), "STATE_CODE": ia.state_code,
                "STATE": ia.state, "YEAR": year, "SEASON_CODE": ia.season, "SEASON": ia.season_name,
                "SAMPLE_CODE": code, "SAMPLE": s, "CROP_CD": ia.crop_cd, "CROP_NM": ia.crop_nm}

    # current year: counts, prepared by, dates
    store.update_crop_rows(ia.state, ia.year, ia.season_name, [{
        **base(ia.year), **{IA_PREFIX + k: str(x) for k, x in ia.current.items() if k in COUNT_FIELDS},
        "PREPARED_BY": v.get("PREPARED_BY", ""), **{k: v.get(k, "") for k in DATES}}])

    # previous year: the counts typed / confirmed here
    changed = any(prev.get(k, "") != clean(ia.previous.get(k, "")) for k in COUNT_FIELDS)
    if any(prev[k] for k in PREV_EDIT) and (changed or not ia.previous_found):
        store.update_crop_rows(ia.state, ia.previous_year, ia.season_name, [{
            **base(ia.previous_year), **{IA_PREFIX + k: prev[k] for k in COUNT_FIELDS}, "SOURCE": "entered in 6.3"}])

    # 5-year table: CES of the crop (every estimate row of that year), ICS of this estimate — when changed
    read = {r["YEAR"]: r for r in ia.five}
    for year, (ics_y, ics_se), (ces_y, ces_se) in five:
        if not YEAR_RE.match(year):
            continue
        old = read.get(year) or dict(zip(("YEAR", "ICS", "CES"), [year, *refetch_year(ia, year)]))
        rows = []
        if with_se(ces_y, ces_se) != old["CES"]:
            df = store.all_crops(ia.state, year, ia.season_name)
            samples = set(store.crop_rows(df, ia.season, ia.crop_cd)["SAMPLE"]) if not df.empty else set()
            rows += [{**base(year, s), store.CES_YIELD: ces_y, store.CES_PCT_SE: ces_se}
                     for s in sorted(samples | {ia.sample}, key=lambda s: (s not in ESTIMATE_SAMPLES, s))]
        if with_se(ics_y, ics_se) != old["ICS"]:
            var = variance_of(ics_y, ics_se)
            rows.append({**base(year), "YIELD": ics_y, "PCT_SE": ics_se, "VARIANCE": var,
                         "SE": round(math.sqrt(var), 2) if var is not None else "", "SOURCE": "entered in 6.3"})
        if rows:
            store.update_crop_rows(ia.state, year, ia.season_name, rows)
    path = excel.write_sheets(paths.crop_workbook_file(ia.state, ia.year, ia.season_name, ia.crop_cd, ia.crop_nm),
                              {IA_SHEET: sheet_blocks(ia, v)}, order=SHEET_ORDER, drop=[OLD_IA_SHEET])
    done.mark_ia(ia.state, ia.year, ia.season, ia.season_name, ia.samples, ia.crop_cd, path, IA_SHEET)   # F47
    return path


def sheet_blocks(ia: IAData, v: dict) -> list:
    """Sheet "Information Accompanying": the form exactly as on IA.pdf (one page)."""
    return [("form", layout(ia, v))]
