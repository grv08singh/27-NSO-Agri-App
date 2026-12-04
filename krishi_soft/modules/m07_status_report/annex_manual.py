"""7.3 Annexures — Annex-XVI, XVII and XVIII: prepared by hand from outside data (DES / training records), typed on
the 7.3 page for the selected year and the previous year, saved per year in CSV files and written into
Annexures.xlsx (owner, 2026-12-04, README Module 7.3, §8 F54, F55).

  Annex-XVI   training of primary workers: agency, CES training centres organised by SASA, covered by NSO as
              training officer / as observer, total called, total trained, primary workers trained by NSO
  Annex-XVII  crop-wise response under CES: experiments planned and analysed per crop (% = analysed x 100 /
              planned) and the estimated yield (% S.E.). Rows: the crops of the season in the Master List — their
              yield is the CES yield of Annex-XXV (All_Crops.csv, yields.py) — and **as many added rows as the
              CES data received has crops** (F55): crop name typed, yield (% S.E.) kept here (CES_YIELD)
  Annex-XVIII supervision of experiments under CES: planned, supervised in total and at harvest (% of planned)

Storage: a07_Status_Report/<State>/<Year>/<Season>/Annex_XVI.csv, Annex_XVII.csv, Annex_XVIII.csv of
**that** year (one row per season, per crop for XVII), so next year the previous-year columns are filled in from
them. Values: a number, NA, or empty (the agency of XVI and an added crop's name: any text)."""
from __future__ import annotations

from copy import copy
from dataclasses import dataclass, field

import pandas as pd

from krishi_soft.core import paths
from krishi_soft.core.codes import clean, pad
from krishi_soft.core.csv_store import read_csv_str, write_csv_atomic
from krishi_soft.core.years import shift_label
from krishi_soft.modules.m06_estimates.info import parse_with_se, with_se
from krishi_soft.modules.m07_status_report import inputs

ANNEXES = ("XVI", "XVII", "XVIII")
# (field, label on the page) per annexure, in the sheet's column order
FIELDS = {
    "XVI": [("AGENCY", "Agency"),
            ("CENTRES_SASA", "CES training centres organised by SASA"),
            ("NSO_TRAINING_OFFICER", "Covered by NSO as training officer"),
            ("NSO_OBSERVER", "Covered by NSO as observer"),
            ("TOTAL_CALLED", "Total called"),
            ("TOTAL_TRAINED", "Total trained"),
            ("NSO_TRAINED", "Primary workers trained by NSO")],
    "XVII": [("PLANNED", "Planned"), ("ANALYSED", "Analysed")],
    "XVIII": [("PLANNED", "Planned"), ("SUPERVISED_TOTAL", "Supervised — total"),
              ("SUPERVISED_HARVEST", "Supervised — at harvest")],
}
TEXT_FIELDS = {"AGENCY", "CROP_NM"}
NAME, CES = "CROP_NM", "CES_YIELD"            # an added XVII row: its crop name (year '') and yield (% S.E.) per year
LABELS = {(a, f): lab for a, fs in FIELDS.items() for f, lab in fs} | {("XVII", NAME): "crop name",
                                                                       ("XVII", CES): "CES yield (% S.E.)"}
DEFAULT_AGENCY = "सांख्यिकी STATISTICAL"
BASE = ["STATE", "YEAR", "SEASON_CODE", "SEASON"]
CROP_COLS = ["CROP_CD", "CROP_NM"]

Key = tuple[str, str, str, str]   # (annex, year ('' for a crop name), row ('' XVI / XVIII; crop code or '+n'), field)


def is_added(row: str) -> bool:
    """An Annex-XVII row added on the page (not a Master List crop): '+1', '+2', ..."""
    return row.startswith("+")


@dataclass
class ManualTable:
    state: str
    year: str
    season: str
    season_name: str
    years: list[str]                          # [selected year, previous year] — the order of the sheets
    crops: list[inputs.Crop]                  # the season's crops in the Master List: the first XVII rows
    values: dict[Key, str] = field(default_factory=dict)
    added: list[str] = field(default_factory=list)        # XVII added rows '+1' ... (as saved)
    added_cd: dict[str, str] = field(default_factory=dict)  # their CROP_CD in the files (kept as it was)

    def codes(self) -> list[str]:
        return [pad(str(c.code), 2) for c in self.crops]

    def keys(self, annex: str):
        rows = self.codes() if annex == "XVII" else [""]
        for y in self.years:
            for cd in rows:
                for f, _ in FIELDS[annex]:
                    yield (annex, y, cd, f)

    def add_row(self) -> str:
        """A new empty XVII row id (the page adds rows; saved when it has a crop name)."""
        n = max([int(r[1:]) for r in self.added] + [int(k[2][1:]) for k in self.values if is_added(k[2])] + [0])
        rid = f"+{n + 1}"
        self.values[("XVII", "", rid, NAME)] = ""
        for y in self.years:
            for f in ("PLANNED", "ANALYSED", CES):
                self.values[("XVII", y, rid, f)] = ""
        return rid


def _columns(annex: str) -> list[str]:
    return BASE + (CROP_COLS if annex == "XVII" else []) + [f for f, _ in FIELDS[annex]] + \
        ([CES] if annex == "XVII" else [])


def _file(t: ManualTable, year: str, annex: str):
    return paths.annex_input_file(t.state, year, t.season_name, annex)


def _rows(df, season: str):
    return df[df["SEASON_CODE"].map(lambda v: clean(v).lstrip("0")) == season.lstrip("0")] if not df.empty else df


def load(state: str, year: str, season: str, ctx: inputs.Context | None = None) -> ManualTable:
    ctx = ctx or inputs.context(state, year, season)
    t = ManualTable(state, year, ctx.season, ctx.season_name, [year, shift_label(year, -1)], ctx.crops)
    codes = set(t.codes())
    by_name: dict[str, str] = {}                          # an added crop's name (upper) -> its row id
    for annex in ANNEXES:
        for k in t.keys(annex):
            t.values[k] = DEFAULT_AGENCY if k[3] == "AGENCY" else ""
        for y in t.years:
            rows = _rows(read_csv_str(_file(t, y, annex), _columns(annex)), t.season)
            for _, r in rows.iterrows():
                row = ""
                if annex == "XVII":
                    cd = pad(clean(r["CROP_CD"]), 2) if clean(r["CROP_CD"]) else ""
                    if cd in codes:
                        row = cd
                    else:                                 # a crop of the CES data only: an added row
                        name = clean(r["CROP_NM"])
                        if not name:
                            continue
                        row = by_name.get(name.upper())
                        if row is None:
                            row = by_name[name.upper()] = t.add_row()
                            t.added.append(row)
                            t.added_cd[row] = clean(r["CROP_CD"])
                            t.values[("XVII", "", row, NAME)] = name
                        t.values[("XVII", y, row, CES)] = with_se(*parse_with_se(r[CES])) if clean(r[CES]) else ""
                for f, _ in FIELDS[annex]:
                    if (annex, y, row, f) in t.values and clean(r[f]):
                        t.values[(annex, y, row, f)] = clean(r[f])
    return t


def parse(f: str, text: str) -> str:
    """The value as saved: a number as typed, 'NA', '' — ValueError otherwise (the agency, a crop name: any text;
    a yield: 1000, 1000(5.20) or NA)."""
    v = clean(text)
    if f in TEXT_FIELDS or not v:
        return v
    if f == CES:
        return with_se(*parse_with_se(v))
    if v.upper() == "NA":
        return "NA"
    try:
        x = float(v.replace(",", ""))
    except ValueError:
        raise ValueError(v) from None
    if x < 0 or x != x:
        raise ValueError(v)
    return str(int(x)) if x.is_integer() else str(x)


def check(t: ManualTable, typed: dict[Key, str]) -> dict[Key, str]:
    """typed {key: text} -> {key: value} of the values that changed; ValueError listing every value that cannot be
    read, added XVII rows with values but no crop name, and crop names given twice (nothing is saved then)."""
    names = {pad(str(c.code), 2): c.name for c in t.crops}
    changes, bad, parsed = {}, [], {}
    for key, text in typed.items():
        annex, y, row, f = key
        try:
            v = parsed[key] = parse(f, text)
        except ValueError:
            who = f" {names.get(row) or clean(typed.get(('XVII', '', row, NAME), '')) or 'added row'}" if row else ""
            bad.append(f"Annex-{annex} {y}{who} {LABELS[(annex, f)]}: '{clean(text)}'".replace("  ", " "))
            continue
        if v != t.values.get(key, ""):
            changes[key] = v
    seen = {n.upper(): n for n in names.values()}
    for row in sorted({k[2] for k in typed if k[0] == "XVII" and is_added(k[2])}, key=lambda r: int(r[1:])):
        name = parsed.get(("XVII", "", row, NAME), "")
        filled = [v for k, v in parsed.items() if k[2] == row and k[3] != NAME and v]
        if not name and filled:
            bad.append(f"Annex-XVII: an added row has values but no crop name ({', '.join(filled[:3])})")
        elif name and name.upper() in seen:
            bad.append(f"Annex-XVII: crop '{name}' is in two rows")
        elif name:
            seen[name.upper()] = name
    if bad:
        raise ValueError("Type a number or NA (a yield as 1000 or 1000(5.20)) — these cannot be saved:\n"
                         + "\n".join(bad))
    return changes


def _base(t: ManualTable, y: str) -> dict:
    return {"STATE": t.state, "YEAR": y, "SEASON_CODE": t.season, "SEASON": t.season_name}


def save(t: ManualTable, changes: dict[Key, str]) -> int:
    """Write into the CSV of each year: XVI / XVIII — the season's row of a changed year; XVII — when anything of it
    changed, all its rows of the season in both years (Master List crops with a value, added rows with a crop name;
    an added row whose name was cleared is dropped). Returns len(changes)."""
    values = {**t.values, **changes}
    for annex in ("XVI", "XVIII"):
        for y in {k[1] for k in changes if k[0] == annex}:
            path = _file(t, y, annex)
            df = read_csv_str(path, _columns(annex))
            row = _base(t, y) | {f: values.get((annex, y, "", f), "") for f, _ in FIELDS[annex]}
            out = pd.concat([df[~df.index.isin(_rows(df, t.season).index)],
                             pd.DataFrame([row], columns=_columns(annex))], ignore_index=True).fillna("")
            write_csv_atomic(out, path)
    if any(k[0] == "XVII" for k in changes):
        names = {pad(str(c.code), 2): c.name for c in t.crops}
        added = sorted({k[2] for k in values if k[0] == "XVII" and is_added(k[2])}, key=lambda r: int(r[1:]))
        for y in t.years:
            new = []
            for cd in t.codes():
                vals = {f: values.get(("XVII", y, cd, f), "") for f, _ in FIELDS["XVII"]}
                if any(vals.values()):
                    new.append(_base(t, y) | {"CROP_CD": cd, "CROP_NM": names[cd], CES: ""} | vals)
            for rid in added:
                name = values.get(("XVII", "", rid, NAME), "")
                if name:
                    new.append(_base(t, y) | {"CROP_CD": t.added_cd.get(rid, ""), "CROP_NM": name,
                                              CES: values.get(("XVII", y, rid, CES), "")}
                               | {f: values.get(("XVII", y, rid, f), "") for f, _ in FIELDS["XVII"]})
            path = _file(t, y, "XVII")
            df = read_csv_str(path, _columns("XVII"))
            out = pd.concat([df[~df.index.isin(_rows(df, t.season).index)],
                             pd.DataFrame(new, columns=_columns("XVII"))], ignore_index=True).fillna("")
            write_csv_atomic(out, path)
    return len(changes)


def xvii_rows(t: ManualTable) -> list[tuple[str, str, str]]:
    """The rows of Annex-XVII in order: (row id, label in the sheet, crop name) — Master List crops, then the added
    rows that have a crop name."""
    out = [(pad(str(c.code), 2), f"{c.hindi}/ {c.name}" if c.hindi else c.name, c.name) for c in t.crops]
    added = sorted({k[2] for k in t.values if k[0] == "XVII" and is_added(k[2])}, key=lambda r: int(r[1:]))
    for rid in added:
        name = t.values.get(("XVII", "", rid, NAME), "")
        if name:
            out.append((rid, name, name))
    return out


# ---------------------------------------------------------------- Annexures.xlsx
def _xl(v: str):
    v = clean(v)
    if not v or v == "NA":
        return v or None
    x = float(v)
    return int(x) if x.is_integer() else x


def _num(v: str) -> float | None:
    try:
        return float(clean(v))
    except ValueError:
        return None


def _pct(part: str, whole: str):
    a, b = _num(part), _num(whole)
    if a is not None and b:
        return round(a * 100 / b, 2)
    return "NA" if "NA" in (clean(part), clean(whole)) else None


def _with_pct(part: str, whole: str):
    """'8930 (94.27)' — supervised experiments with their % of the planned ones (the NSO sheets' style)."""
    v, p = _xl(part), _pct(part, whole)
    if v is None or v == "NA" or not isinstance(p, float):
        return v
    return f"{v} ({p:.2f})"


def _hide(ws, rows) -> None:
    for r in rows:
        ws.row_dimensions[r].hidden = True


def insert_rows(ws, at: int, count: int, like: int) -> None:
    """Insert `count` rows before row `at`, formatted as row `like` (fonts, borders, height); merged cells, row
    heights / hidden flags and the print area below move down with them (openpyxl moves only the cells)."""
    if count <= 0:
        return
    merged = [rg for rg in list(ws.merged_cells.ranges) if rg.min_row >= at]
    for rg in merged:
        ws.unmerge_cells(str(rg))
    dims = {r: (d.height, d.hidden) for r, d in list(ws.row_dimensions.items()) if r >= at}
    ws.insert_rows(at, count)
    for r in sorted(dims, reverse=True):
        ws.row_dimensions[r + count].height, ws.row_dimensions[r + count].hidden = dims[r]
    for rg in merged:
        ws.merge_cells(start_row=rg.min_row + count, start_column=rg.min_col, end_row=rg.max_row + count,
                       end_column=rg.max_col)
    for r in range(at, at + count):
        ws.row_dimensions[r].height, ws.row_dimensions[r].hidden = ws.row_dimensions[like].height, False
        for c in range(1, ws.max_column + 1):
            src = ws.cell(like, c)
            if src.has_style:
                ws.cell(r, c)._style = copy(src._style)
    if ws.print_area:
        area = ws.print_area.split("!")[-1].replace("$", "")
        first, last = area.split(":")
        col = last.rstrip("0123456789")
        row = int(last[len(col):])
        if row >= at:
            ws.print_area = f"{first}:{col}{row + count}"


def _state_line(ctx: inputs.Context) -> str:
    return f"राज्य/STATE: {ctx.state_hindi}/{ctx.state_upper}"


def _season_line(ctx: inputs.Context) -> str:
    return f"मौसम: {ctx.season_hindi}\nSEASON: {ctx.season_name}"


XVII_FIRST, XVII_SLOTS, XVII_SECOND = 10, 10, range(20, 31)    # crop rows of the season; the 2nd season block
XVI_ROWS = (11, 13)
XVIII_ROW = 9


def fill(wb, ctx: inputs.Context, t: ManualTable, ces: dict[tuple[str, str], str]) -> list[str]:
    """Write Annex-XVI / XVII / XVIII; `ces` {(crop_cd, year): '1450(3.50)'} = the CES yields of Annex-XXV.
    Returns warnings."""
    warnings = []
    y, py = t.years
    v = t.values

    ws = wb["Annex-XVI"]
    ws["A2"] = _state_line(ctx)
    ws["A3"] = f"वर्ष {y} और {py} के दौरान प्राथमिक कर्मियों का प्रशिक्षण"
    ws["A4"] = f"TRAINING OF PRIMARY WORKERS DURING THE YEAR {y} & {py}"
    for r, yr in zip(XVI_ROWS, t.years):
        ws.cell(r, 1).value = yr
        ws.cell(r, 2).value = v[("XVI", yr, "", "AGENCY")] or DEFAULT_AGENCY
        for col, f in ((3, "CENTRES_SASA"), (4, "NSO_TRAINING_OFFICER"), (6, "NSO_OBSERVER"), (7, "TOTAL_CALLED"),
                       (8, "TOTAL_TRAINED"), (9, "NSO_TRAINED")):
            ws.cell(r, col).value = _xl(v[("XVI", yr, "", f)])
        ws.merge_cells(start_row=r, start_column=4, end_row=r, end_column=5)    # under "as training officer" (D:E)

    ws = wb["Annex-XVII"]
    ws["A2"] = _state_line(ctx)
    ws["A3"] = (f"वर्ष {y} और {py} के दौरान सीईएस के अंतर्गत फसलवार प्रत्युत्तर और आकलनों के बारे में शुद्धता का स्तर ।\n"
                f"CROPWISE RESPONSE AND LEVEL OF PRECISION OF ESTIMATES UNDER CES DURING {y} AND {py}.")
    ws["B4"], ws["F4"], ws["A8"] = y, py, -1
    ws["A9"] = _season_line(ctx)
    rows = xvii_rows(t)
    extra = max(0, len(rows) - XVII_SLOTS)                   # more crops than the sheet's 10 rows: insert (F55)
    insert_rows(ws, XVII_FIRST + XVII_SLOTS, extra, like=XVII_FIRST + XVII_SLOTS - 1)
    for i, (rid, label, _) in enumerate(rows):
        r = XVII_FIRST + i
        ws.cell(r, 1).value = label
        for c0, yr in ((2, y), (6, py)):
            planned, analysed = v.get(("XVII", yr, rid, "PLANNED"), ""), v.get(("XVII", yr, rid, "ANALYSED"), "")
            ws.cell(r, c0).value = _xl(planned)
            ws.cell(r, c0 + 1).value = _xl(analysed)
            ws.cell(r, c0 + 2).value = _pct(analysed, planned)
            yld = v.get(("XVII", yr, rid, CES), "") if is_added(rid) else ces.get((rid, yr), "")
            ws.cell(r, c0 + 3).value = yld or None
    _hide(ws, range(XVII_FIRST + len(rows), XVII_FIRST + XVII_SLOTS))
    _hide(ws, (r + extra for r in XVII_SECOND))              # the sheet's second season: one season per workbook

    ws = wb["Annex-XVIII"]
    ws["A2"] = _state_line(ctx)
    ws["A3"] = (f"वर्ष {y} और {py} के दौरान सीईएस के अंतर्गत प्रयोगों का पर्यवेक्षण ।\n"
                f"SUPERVISION OF EXPERIMENTS UNDER C.E.S. DURING {y} AND {py}.")
    ws["B5"], ws["E5"], ws["A7"] = y, py, -1
    ws["A8"] = _season_line(ctx)
    for c0, yr in ((2, y), (5, py)):
        planned = v[("XVIII", yr, "", "PLANNED")]
        ws.cell(XVIII_ROW, c0).value = _xl(planned)
        ws.cell(XVIII_ROW, c0 + 1).value = _with_pct(v[("XVIII", yr, "", "SUPERVISED_TOTAL")], planned)
        ws.cell(XVIII_ROW, c0 + 2).value = _with_pct(v[("XVIII", yr, "", "SUPERVISED_HARVEST")], planned)
    _hide(ws, (10, 11))                                      # the second season
    return warnings
