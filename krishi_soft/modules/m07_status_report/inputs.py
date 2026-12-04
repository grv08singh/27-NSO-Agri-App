"""The two 'State Details' input books of the report workbooks, built from the app's data (README Module 8.2, §8 F35).

In Excel the chain starts from 'CY State Details & Capital-N.xlsx' (current year) and 'PY State Details ...'
(previous year): sheet RC-7 (the cleaned RC7 rows) and sheet Crops (state, year, season and crop list with Hindi
names). Here:
  RC-7  / RC-7(PY)    = RC7.csv of 8.1 for the year / the previous year (same season); no file -> no rows
  Crops / Crops(PY)   = from the Master List: state (STATENAME upper-case, code, HSTATENAME), YEAR label, season
                        (SEASONNAME, code, HSEASONNAME), crops of the season in Master List order (the crop as RC7
                        has it after 8.1's merge 55 -> 12, 57 -> 56, 52 -> 14), CROP_NM and HCROPNAME at crop level;
                        the previous year uses the same crop list (the annexures put both years side by side by row).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from krishi_soft.core import paths, repo
from krishi_soft.core.codes import clean, crop_cd, pad, strip_zeros
from krishi_soft.core.xlcalc import ArraySheet, FormulaSheet, Sheet
from krishi_soft.core.years import shift_label
from krishi_soft.modules.m08_status_report.rc7 import merged_crop

RC7_LAYOUT = ["RC", "ST", "YR", "SESON", "CROP", "NEXP", "NEXNR", "CONFAC", "STAT", "DIST", "VILL", "RSV", "EXPNO",
              "STAGIN", "REXML", "CCE", "CFC", "RCSSN", "E1", "E2", "E9", "E10", "E11", "E12", "ADH", "QTYG", "QTYP",
              "E13", "EQST", "EQSB", "EQSW", "EQSP", "E14", "STYPE", "E3", "SVARC", "SEEDR", "E4", "IRR", "E5", "IRRP",
              "NIRR", "FERTC", "E6", "QTN", "CODN", "QTP", "CODP", "QTK", "CODK", "MANUR", "E7", "PEST", "E8", "E15",
              "REJ", "CROPER", "CROPCON", "AFFECT"]
MAX_CROPS = 15                                   # the Crops sheet and every table have 15 crop rows
DISTRICTS = 242                                  # Crops!M2:M243 (district numbers, as in the reference)
HINDI_DROP = {"असिंचित", "सिंचित", "ए", "बी"}      # irrigation / cotton A-B parts of HCROPNAME


@dataclass
class Crop:
    code: int
    name: str
    hindi: str


@dataclass
class Context:
    state: str
    year: str
    season: str                                   # SEASONCODE (zero-stripped)
    season_name: str
    state_code: int
    state_upper: str
    state_hindi: str
    season_hindi: str
    crops: list[Crop]
    warnings: list[str] = field(default_factory=list)

    @property
    def previous_year(self) -> str:
        return shift_label(self.year, -1)


def _common_name(names: list[str]) -> str:
    names = [n for n in dict.fromkeys(clean(x) for x in names) if n]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    prefix = os.path.commonprefix(names).rstrip("_- ")
    return prefix or names[0]


def hindi_crop(names: list[str]) -> str:
    """'कपास-असिंचित-ए', 'कपास-सिंचित-बी' -> 'कपास'; 'धान-कार' stays."""
    out = []
    for n in names:
        parts = [p.strip() for p in clean(n).split("-")]
        kept = "-".join(p for p in parts if p and p not in HINDI_DROP)
        if kept and kept not in out:
            out.append(kept)
    return out[0] if len(out) == 1 else _common_name(out)


def context(state: str, year: str, season: str) -> Context:
    ml = repo.load_masterlist(state, year)
    if ml.empty:
        raise ValueError(f"No Master List for {state} {year}")
    m = ml[ml["SEASONCODE"].map(strip_zeros) == strip_zeros(season)]
    if m.empty:
        raise ValueError(f"Season {season} is not in the Master List")
    first = m.iloc[0]
    states = ml["STATE"].map(lambda v: pad(v, 2))
    code = int(states[states.str.isdigit()].mode().iat[0])
    given = m["CROP_CD"] if "CROP_CD" in m.columns else pd.Series("", index=m.index)
    target = [merged_crop(c if clean(c) else crop_cd(cc)) for c, cc in zip(given, m["CROPCODE"])]
    m = m.assign(_CROP=target)
    crops, warnings = [], []
    for crop in dict.fromkeys(target):
        part = m[m["_CROP"] == crop]
        nm = _common_name(part["CROP_NM"].tolist()) if "CROP_NM" in part.columns else ""
        hi = hindi_crop(part["HCROPNAME"].tolist()) if "HCROPNAME" in part.columns else ""
        crops.append(Crop(int(crop), nm or clean(part["CROPNAME"].iat[0]), hi))
    if len(crops) > MAX_CROPS:
        warnings.append(f"{len(crops)} crops in the season; the tables have {MAX_CROPS} rows — the last "
                        f"{len(crops) - MAX_CROPS} are left out.")
        crops = crops[:MAX_CROPS]
    return Context(state, year, strip_zeros(season), clean(first["SEASONNAME"]) or str(season), code,
                   clean(first.get("STATENAME", state)).upper() or state.upper(), clean(first.get("HSTATENAME", "")),
                   clean(first.get("HSEASONNAME", "")), crops, warnings)


# ---------------------------------------------------------------- sheets
def rc7_sheet(df: pd.DataFrame) -> ArraySheet:
    """RC-7 sheet: row 1 = the 59 column names, then the rows as numbers (blank cells stay blank)."""
    n = len(df)
    cols = {}
    for c, name in enumerate(RC7_LAYOUT, start=1):
        a = np.full(max(n + 1, 5001) + 1, None, dtype=object)
        a[1] = name
        if name in df.columns:
            vals = pd.to_numeric(df[name].map(clean).replace("", np.nan), errors="coerce").to_numpy()
            a[2:n + 2] = [None if v != v else float(v) for v in vals.tolist()]
        cols[c] = a
    return ArraySheet(cols)


def crops_sheet(book: str, name: str, ctx: Context, year: str) -> FormulaSheet:
    cells: dict[tuple[int, int], object] = {}

    def put(r, c, v):
        if v not in (None, ""):
            cells[(r, c)] = v
    for c, v in enumerate(["STATE", "STATE_CD", "ST", "ST_CD"], start=1):
        put(1, c, v)
    put(1, 13, "District")
    for c, v in enumerate([ctx.state_upper, float(ctx.state_code), "CENTRAL", 1.0, ctx.state_hindi], start=1):
        put(2, c, v)
    for c, v in enumerate(["YEAR", year, "STATE", 2.0, "वर्ष"], start=1):
        put(3, c, v)
    for c, v in enumerate(["SESON_1", "SESON_1_CD", "SESON_2", "SESON_2_CD", "SESON_1_H", "SESON_2_H"], start=1):
        put(4, c, v)
    put(5, 1, ctx.season_name.upper())
    put(5, 2, float(ctx.season))
    put(5, 5, ctx.season_hindi)
    for c, v in enumerate(["CROP_S1", "CROP_CD_S1", "CROP_S2", "CROP_CD_S2", "Crop_S1_H", "Crop_S2_H"], start=1):
        put(6, c, v)
    for i, crop in enumerate(ctx.crops):
        put(7 + i, 1, crop.name.upper())
        put(7 + i, 2, float(crop.code))
        put(7 + i, 5, crop.hindi)
    for d in range(1, DISTRICTS + 1):
        put(d + 1, 13, float(d))
    return FormulaSheet(book, name, cells)


def rc7_rows(state: str, year: str, season_name: str) -> pd.DataFrame:
    return repo.load_cached(paths.rc7_file(state, year, season_name))


def input_books(ctx: Context) -> tuple[dict[str, dict[str, Sheet]], list[str]]:
    """{'SD_CY': {'RC-7', 'Crops'}, 'SD_PY': {'RC-7(PY)', 'Crops(PY)'}} + warnings."""
    warnings = list(ctx.warnings)
    cy = rc7_rows(ctx.state, ctx.year, ctx.season_name)
    if cy.empty:
        raise ValueError(f"No RC7.csv for {ctx.season_name} {ctx.year} — run 8.1 RC7 Preparation first")
    py = rc7_rows(ctx.state, ctx.previous_year, ctx.season_name)
    if py.empty:
        warnings.append(f"No RC7.csv for {ctx.season_name} {ctx.previous_year} (previous year): its columns are "
                        f"empty — run 8.1 for {ctx.previous_year} to fill them.")
    books = {
        "SD_CY": {"RC-7": rc7_sheet(cy), "Crops": crops_sheet("SD_CY", "Crops", ctx, ctx.year)},
        "SD_PY": {"RC-7(PY)": rc7_sheet(py), "Crops(PY)": crops_sheet("SD_PY", "Crops(PY)", ctx, ctx.previous_year)},
    }
    return books, warnings
