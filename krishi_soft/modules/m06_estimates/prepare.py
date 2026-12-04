"""6.2 Prepare Estimate — service (no tkinter). README §6, Module 6.2.

Same information flow as ESTIMATE.accdb:
  prepare()    Submit: Basic Data (BD) of the selection and the AREA SHEET (one row per district with harvested
               experiments; area remembered, ratios from crop_info.csv on every row)
  calculate()  area sheet -> calc.compute -> INTERMEDIATE TABLE, Variance, (%) S.E., COMPILED DATA; every page is
               saved to <Crop Code>.xlsx (one sheet each), the row to All_Est_Values.csv, the area sheet to
               district_area.csv and the ratios back to crop_info.csv
A page is a list of blocks (excel.py) — the screen shows the same blocks.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from krishi_soft.core import lookups, paths
from krishi_soft.core.codes import clean
from krishi_soft.modules.m06_estimates import calc, data, done, excel, store
from krishi_soft.modules.m06_estimates.info import SHEET_ORDER
from krishi_soft.modules.m06_estimates.selection import (SAMPLE_NAMES, Selection, check, crops as season_crops,
                                                          state_code)

BD, AREA, INTER, VARIANCE, SE, COMPILED = ("Basic Data (BD)", "Area Sheet", "Intermediate Table", "Variance",
                                          "% S.E.", "Compiled Data")
PAGES = [BD, AREA, INTER, VARIANCE, SE, COMPILED]
REPORTS = [INTER, VARIANCE, SE, COMPILED]
RATIO_LABELS = {"DRIAGE_RATIO": "Driage ratio", "RECOVERY_RATIO": "Recovery ratio",
                "CONVERSION_FACTOR": "Conversion factor"}
AREA_EDITABLE = ["AREA", "MERGE_CODE", "MERGE_NAME"]       # ratios: read-only, from the crop's ratios (0 for code 1)
WORKBOOK_ORDER = [COMPILED, INTER, SE, VARIANCE, AREA, BD]                  # 6.2 sheet order of a run in the crop workbook
SHEET_SHORT = {COMPILED: "Compiled", INTER: "Intermediate", SE: "%SE", VARIANCE: "Variance", AREA: "Area", BD: "BD"}
AREA_SHOWN = [c for c in calc.SHEET_COLUMNS if c not in calc.SHEET_RATIOS]   # ratios: one value, shown above
AREA_NOTE = "PLEASE CHECK AREA FOR LATEST AREA UPDATION"
MIN_DISTRICT_EXPT = 4          # Area Sheet: a district with fewer analysed experiments is shown in red
BD_TEXT = ["SEASONCODE", "CROPCODE", "SAMPLE", "STATE", "DISTRICT", "SELORDER", "EXPT"]     # codes kept as text


@dataclass
class Prepared:
    sel: Selection
    state_code: str
    crop_names: dict[str, str]          # CROPCODE -> CROPNAME
    crop_nm: str
    experiments: pd.DataFrame
    basic_data: pd.DataFrame            # data.BD_CAPTIONS columns
    area_sheet: pd.DataFrame            # calc.SHEET_COLUMNS
    ratios: dict[str, str]              # RATIO_COLUMNS -> text (the crop's ratios, copied to every district)
    counts: dict[str, int]
    warnings: list[str] = field(default_factory=list)

    @property
    def missing(self) -> list[str]:
        """What must still be entered before calculating."""
        out = [RATIO_LABELS[k] for k, v in self.ratios.items() if not _positive(v)]
        live = self.area_sheet[self.area_sheet["MERGE_CODE"].map(clean) != calc.MERGED_AWAY]
        need = self.area_sheet[self.area_sheet["AREA"].map(clean) == ""]
        if len(need):
            out.append(f"area of {len(need)} district(s)")
        if any((live[c].map(clean) == "").any() for c in calc.SHEET_RATIOS) and not any(
                not _positive(v) for v in self.ratios.values()):
            out.append("ratios of some districts")
        return out


@dataclass
class Outcome:
    prepared: Prepared
    result: calc.EstimateResult
    pages: dict[str, list]              # page name -> blocks (screen and workbook)
    workbook: Path
    row: dict


def _positive(v) -> bool:
    try:
        return float(clean(v)) > 0
    except ValueError:
        return False


# ---------------------------------------------------------------- Access labels of a selection
def rejected(bd_row: dict) -> bool:
    """A Basic Data row of a rejected schedule (REJ 1): shown in red on the BD page."""
    return clean(bd_row.get("REJ", "")) == "1"


def few_experiments(sheet_row: dict) -> bool:
    """An Area Sheet district with fewer than MIN_DISTRICT_EXPT analysed experiments: shown in red."""
    try:
        return int(float(clean(sheet_row.get("EXPT", "")) or 0)) < MIN_DISTRICT_EXPT
    except ValueError:
        return False


def is_single(sel: Selection) -> bool:
    """Access 'conversion type': 1 = single (one sample, one crop code), 2 = combined."""
    return len(sel.samples) == 1 and len(sel.crops) == 1


def access_sample(sel: Selection) -> str:
    return sel.samples[0] if is_single(sel) else "12"


def sample_name(sel: Selection) -> str:
    """The sample as selected on the screen: Central, State, or Combined when both are selected."""
    return SAMPLE_NAMES.get(sel.samples[0], sel.samples[0]) if len(sel.samples) == 1 else "Combined"


def sample_code(sel: Selection) -> str:
    """Sample in the Estimate ID: 1 Central, 2 State, 3 both (as 6.3)."""
    return sel.samples[0] if len(sel.samples) == 1 else "3"


def sheet_crop(sel: Selection) -> str:
    """CROPCODE of the area sheet: the crop code, or <2-digit crop>00 when combined."""
    return sel.crops[0] if is_single(sel) else f"{sel.crop_cd}00"


def estimate_id(prep: Prepared, year: str) -> str:
    """Estimate ID as in 6.3 Information Accompanying: State_Year_Season_Sample_CropCode(2-digit)."""
    return store.make_id(prep.state_code, year, prep.sel.season, sample_code(prep.sel), prep.sel.crop_cd)


SAMPLE_SHEET_TAGS = {"1": "C", "2": "S"}                                 # both samples: Comb
SHEET_RE = re.compile(r"^(?P<page>.+) \((?P<tag>C|S|Comb)_(?P<code>\d+)\)$")


def area_crop(sel: Selection) -> str:
    """Crop code of a run: the 4-digit code, or <2-digit crop>00 when several codes are estimated together
    (CROPCODE of CropWise_District_Area.csv and the end of the sheet names)."""
    return sel.crops[0] if len(sel.crops) == 1 else f"{sel.crop_cd}00"


def sheet_name(page: str, sel: Selection) -> str:
    """Sheet of <Crop_cd>_<Season_Nm>_<Crop_Nm>.xlsx: '<short page> (<C|S|Comb>_<crop code>)', e.g. 'Compiled (C_0311)',
    '%SE (S_0312)', 'BD (Comb_0300)'."""
    tag = SAMPLE_SHEET_TAGS.get(sel.samples[0], sel.samples[0]) if len(sel.samples) == 1 else "Comb"
    return f"{SHEET_SHORT[page]} ({tag}_{area_crop(sel)})"


def sheet_order(names: list[str]) -> list[str]:
    """All sheets of the crop workbook: Confidential, IA, T-test Pooled / Central / State first, then the 6.2
    runs (C, S, Comb; crop code), each Compiled Data → Intermediate Table → % S.E. → Variance → Area Sheet → BD."""
    rank = {"C": 0, "S": 1, "Comb": 2}
    first = [n for n in SHEET_ORDER if n in names]

    def key(n: str):
        m = SHEET_RE.match(n)
        short = [SHEET_SHORT[p] for p in WORKBOOK_ORDER]
        if not m or m["page"] not in short:
            return (9, "", 99, n)
        return (rank[m["tag"]], m["code"], short.index(m["page"]), n)
    return first + sorted([n for n in names if n not in first], key=key)


# ---------------------------------------------------------------- area sheet editing (form 'area estimate')
def normalise_sheet(sheet: pd.DataFrame) -> pd.DataFrame:
    """merge district name (free text as in Access) filled from the merge dist code when left blank; merge dist
    code 1 sets the district's conversion factor, driage ratio and recovery ratio to 0 (the form's
    mdistric_code_AfterUpdate)."""
    out = sheet.copy()
    names = dict(zip(out["DISTRICT"], out["DISTRICTNAME"]))
    for i, r in out.iterrows():
        code = clean(r["MERGE_CODE"])
        out.at[i, "MERGE_CODE"] = code
        out.at[i, "MERGE_NAME"] = clean(r["MERGE_NAME"])
        if code == calc.MERGED_AWAY:
            for c in calc.SHEET_RATIOS:
                out.at[i, c] = "0"
        elif not code:
            out.at[i, "MERGE_NAME"] = ""
        elif not out.at[i, "MERGE_NAME"]:
            out.at[i, "MERGE_NAME"] = names.get(code, "")
    return out


def apply_ratios(sheet: pd.DataFrame, ratios: dict[str, str]) -> pd.DataFrame:
    """Copy the crop's ratios to every district that is not merged away (Access: the setting form's ratios go to
    every row of the area sheet)."""
    out = sheet.copy()
    live = out["MERGE_CODE"].map(clean) != calc.MERGED_AWAY
    for c in calc.SHEET_RATIOS:
        out.loc[live, c] = clean(ratios.get(c, ""))
    return out


# ---------------------------------------------------------------- Submit
def prepare(state: str, year: str, sel: Selection) -> Prepared:
    table = season_crops(state, year, sel.season)
    errs = check(sel, table, state, year)
    if errs:
        raise ValueError("\n".join(errs))
    names = dict(zip(table["CROPCODE"], table["CROPNAME"]))
    nms = dict(zip(table["CROPCODE"], table["CROP_NM"]))
    exp = data.experiments(state, year, sel.season, sel.samples, sel.crops)
    if exp.empty:
        raise ValueError("No Master List rows for this selection")
    data.require_validated(exp, ", ".join(sel.crops))
    st = state_code(state, year)
    warnings = []
    cnt = data.counts(exp)
    if cnt["ANALYSED"] == 0:
        warnings.append("No validated harvested experiment in this selection — run Module 6.1 first")

    # ratios from crop_info (first selected crop code that has a value)
    info = lookups.load_crop_info()
    ratios, differ = {}, []
    for col in lookups.RATIO_COLUMNS:
        vals = [info.value(lookups.crop_key(st, sel.season, c), col) for c in sel.crops]
        found = [v for v in vals if v]
        ratios[col] = found[0] if found else ""
        if len(set(found)) > 1:
            differ.append(f"{RATIO_LABELS[col]} differs between the selected crop codes ({', '.join(found)}) — "
                          f"{found[0]} is used")
    warnings += differ

    # area sheet: districts with harvested experiments (Access basictable query)
    h = data.harvested(exp)
    districts = h.groupby("DISTRICT", sort=False).agg(DISTRICTNAME=("DISTRICTNAME", "first"),
                                                       EXPT=("UID", "size")).reset_index()
    key = pd.to_numeric(districts["DISTRICT"], errors="coerce").fillna(9999)
    districts = districts.assign(_k=key).sort_values("_k").drop(columns="_k").reset_index(drop=True)
    base = store.area_sheet(state, year, sel.season_name, area_crop(sel), districts)
    base["CROPCODE"] = sheet_crop(sel)
    base["EXPT"] = districts["EXPT"].astype(int).astype(str).values
    for c in calc.SHEET_RATIOS:
        base[c] = ""
    sheet = normalise_sheet(apply_ratios(base, ratios))[calc.SHEET_COLUMNS]
    planned = set(exp["DISTRICT"]) - set(districts["DISTRICT"])
    if planned:
        nm = dict(zip(exp["DISTRICT"], exp["DISTRICTNAME"]))
        warnings.append("No analysed experiment (not on the area sheet): "
                        + ", ".join(f"{d} {nm.get(d, '')}".strip() for d in sorted(planned)))
    crop_nm = nms.get(sel.crops[0], "") if sel.crops else ""
    return Prepared(sel, st, {c: names.get(c, "") for c in sel.crops}, crop_nm, exp, data.basic_data(exp, st),
                    sheet, ratios, cnt, warnings)


# ---------------------------------------------------------------- NEXT on the area sheet
def calculate(state: str, year: str, prep: Prepared, area_sheet: pd.DataFrame, ratios: dict[str, str],
              prepared_by: str = "", today: date | None = None) -> Outcome:
    sel = prep.sel
    bad = [RATIO_LABELS[k] for k in lookups.RATIO_COLUMNS if not _positive(ratios.get(k, ""))]
    if bad:
        raise ValueError("Enter a number greater than 0 for: " + ", ".join(bad))
    sheet = normalise_sheet(area_sheet.reindex(columns=calc.SHEET_COLUMNS, fill_value=""))
    live = sheet["MERGE_CODE"] != calc.MERGED_AWAY
    for c in calc.SHEET_RATIOS:                                  # a blank district ratio = the crop's ratio
        blank = live & (sheet[c].map(clean) == "")
        sheet.loc[blank, c] = clean(ratios[c])
    errs = calc.check_sheet(sheet)
    if errs:
        raise ValueError("Area sheet:\n" + "\n".join(errs))

    lookups.set_crop_values({lookups.crop_key(prep.state_code, sel.season, c):
                             {k: clean(ratios[k]) for k in lookups.RATIO_COLUMNS} for c in sel.crops},
                            base={lookups.crop_key(prep.state_code, sel.season, c):
                                  {"CROPNAME": prep.crop_names.get(c, ""), "CROP_NM": prep.crop_nm} for c in sel.crops})
    store.save_area_sheet(state, year, sel.season_name, area_crop(sel), sheet)

    res = calc.compute(data.harvested(prep.experiments), sheet)
    cnt = prep.counts
    row = {"STATE": prep.state_code, "YEAR": year, "SEASON": sel.season, "SEASONNAME": sel.season_name,
           "STATENAME": state, "CROP_CD": sel.crop_cd, "SAMPLES": sel.samples_key, "CROPCODES": sel.crops_key,
           "CROP_NM": prep.crop_nm, "YIELD": res.yield_, "VARIANCE": res.variance_value, "AREA": res.area,
           "PLANNED": cnt["PLANNED"], "ANALYSED": res.analysed, "SE": res.se_value, "PCT_SE": res.pct_se,
           "REJECTED": cnt["REJECTED"], "DRIAGE_RATIO": ratios["DRIAGE_RATIO"],
           "RECOVERY_RATIO": ratios["RECOVERY_RATIO"], "CONVERSION_FACTOR": ratios["CONVERSION_FACTOR"],
           "PREPARED_BY": prepared_by}
    pages = page_blocks(state, year, prep, sheet, res, row, ratios, prepared_by)
    sheets = {sheet_name(name, sel): blocks for name, blocks in pages.items()}
    path = paths.crop_workbook_file(state, year, sel.season_name, sel.crop_cd, prep.crop_nm)
    old = [n.replace(f"{SHEET_SHORT[p]} (", f"{p} ").rstrip(")") for p, n in
           ((p, sheet_name(p, sel)) for p in WORKBOOK_ORDER)]           # 'Compiled Data C_0311' (earlier names)
    names = [n for n in dict.fromkeys(excel.sheet_names(path) + list(sheets)) if n not in old]
    wb = excel.write_sheets(path, sheets, order=sheet_order(names), drop=old)
    store.save_estimate_row(state, year, sel.season_name, row)
    done.mark_prepared(state, year, sel, wb, list(sheets))        # locked on the page until its inputs change (F47)
    prep.warnings[:] = list(dict.fromkeys(prep.warnings + res.warnings))
    return Outcome(prep, res, pages, wb, row)


# ---------------------------------------------------------------- pages (Access forms / reports)
def show(v) -> str:
    """Display text of a number."""
    if v is None or (isinstance(v, float) and v != v):
        return ""
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else f"{v:.4f}".rstrip("0").rstrip(".")
    return str(v)


def header_fields(state: str, year: str, prep: Prepared, ratios: dict, prepared_by: str,
                  with_cf: bool = False) -> list[tuple[str, str]]:
    """Page header of the Access reports (4 pairs per row)."""
    sel = prep.sel
    crop = prep.crop_names.get(sel.crops[0], "") if is_single(sel) else sheet_crop(sel)
    out = [("year", year), ("crop", crop), ("STATE", state), ("driage ratio", clean(ratios.get("DRIAGE_RATIO", ""))),
           ("season", sel.season_name), ("sample", sample_name(sel)), ("prepared by", prepared_by),
           ("recovery ratio", clean(ratios.get("RECOVERY_RATIO", "")))]
    if with_cf:
        out.append(("cf", clean(ratios.get("CONVERSION_FACTOR", ""))))
    return out


INTER_HEADINGS = {"DISTRICT": "DISTRICT", "PLUS": "+", "MDISTRICT": "DISTRICT", "EXPT": "EXPT",
                  "GREEN": "Average Yield", "CCF": "CCF", "DRY": "Average Yield (dry)", "AREA": "AREA",
                  "AVY": "Avy*Area"}
VARIANCE_HEADINGS = {"DISTRICT": "District", "PLUS": "+", "MDISTRICT": "District", "ni": "ni", "nij2": "Σnij²",
                     "mi-1": "mi-1", "ni-mi": "ni-mi", "i": "(ni² - Σnij²) / (ni x (mi-1))", "ai": "ai",
                     "ai2/ni": "ai² / ni", "col11": "ai² x Σnij² / (ni x i)", "col12": "Σyijk²",
                     "col13": "Σ(yijk)² / nij", "col14": "Σ(yik)² / ni"}
SE_HEADINGS = {"ITEM": "", "EQ1": "=", "FORMULA": "Formula", "WORK": "With values", "EQ2": "=", "VALUE": "Value"}


def _plus(r) -> str:
    return "+" if r["mdistric name"] else ""


def intermediate_page(d: pd.DataFrame, res: calc.EstimateResult) -> tuple[pd.DataFrame, str]:
    rows = [{"DISTRICT": r["DISTRICTNAME"], "PLUS": _plus(r), "MDISTRICT": r["mdistric name"], "EXPT": show(r["expt"]),
             "GREEN": show(r["agreenyield"]), "CCF": f"{r['ccf']:.2f}" if calc._nn(r["ccf"]) is not None else "",
             "DRY": show(r["dryyield"]), "AREA": show(r["area"]), "AVY": show(r["avy*area"])}
            for r in d.to_dict("records")]
    rows.append({"DISTRICT": "TOTAL", "AREA": show(res.intermediate["Σ area"]),
                 "AVY": show(res.intermediate["Σ avy*area"])})
    df = pd.DataFrame(rows, columns=list(INTER_HEADINGS)).fillna("")
    text = (f"WEIGHTED AVERAGE YIELD = {show(res.intermediate['Σ avy*area'])} / {show(res.intermediate['Σ area'])}"
            f" = {show(res.yield_)} kg/hac")
    return df, text


def variance_page(d: pd.DataFrame, res: calc.EstimateResult) -> pd.DataFrame:
    rows = [{"DISTRICT": r["DISTRICTNAME"], "PLUS": _plus(r), "MDISTRICT": r["mdistric name"], "ni": show(r["expt"]),
             "nij2": show(r["nij2"]), "mi-1": show(r["mi-1"]), "ni-mi": show(r["ni-mi"]), "i": show(r["i"]),
             "ai": show(r["area"]), "ai2/ni": show(r["ai2/ni"]), "col11": show(r["col.11 term"]),
             "col12": show(r["col.12 term"]), "col13": show(round(r["col11"])), "col14": show(r["col12"])}
            for r in d.to_dict("records")]
    v = res.variance
    rows.append({"DISTRICT": "TOTAL=", "ni": show(v["col.4"]), "nij2": show(v["col.5"]), "mi-1": show(v["col.6"]),
                 "ni-mi": show(v["col.7"]), "i": show(v["col.8"]), "ai": show(v["col.9"]), "ai2/ni": show(v["col.10"]),
                 "col11": show(v["col.11"]), "col12": show(v["col.12"]), "col13": show(round(v["col.13"])),
                 "col14": show(v["col.14"])})
    return pd.DataFrame(rows, columns=list(VARIANCE_HEADINGS)).fillna("")


def se_page(res: calc.EstimateResult) -> pd.DataFrame:
    v, s, na = res.variance, res.se, "Not Applicable"
    c = lambda k: show(v[k]) if k == "col.9" else show(round(v[k]))      # columns are whole numbers but area
    ccf = res.intermediate["Average CCF"]
    ccf_t = "" if ccf is None else f"{ccf:.4f}".rstrip("0").rstrip(".")
    if s["Sw2"] == na:
        var_work = f"{show(s['Sb2'])} x {c('col.10')} / ({c('col.9')})²"
    else:
        var_work = (f"({show(s['Sw2'])} x {c('col.10')} + {show(s['Sb2-Sw2'])} x {c('col.11')}) / "
                    f"({c('col.9')})²")
    rows = [("Sb2", "(Col.13 - Col.14) / Col.6", f"({c('col.13')} - {c('col.14')}) / {c('col.6')}", s["Sb2"]),
            ("Sw2", "(Col.12 - Col.13) / Col.7",
             na if s["Sw2"] == na else f"({c('col.12')} - {c('col.13')}) / {c('col.7')}", s["Sw2"]),
            ("Sb2-Sw2", "Sb2 - Sw2", na if s["Sw2"] == na else f"{show(s['Sb2'])} - {show(s['Sw2'])}", s["Sb2-Sw2"]),
            ("Variance", "(Sw2 x Col.10 + (Sb2-Sw2) x Col.11) / (Col.9)²", var_work, s["Variance"]),
            ("Variance (dry)", "Variance x CCf²", f"{show(s['Variance'])} x ({ccf_t})²", s["Variance (dry)"]),
            ("SE", "√Variance(dry)", f"√{show(s['Variance (dry)'])}", s["SE"]),
            ("% SE", "SE / Yield x 100", f"{show(s['SE'])} / {show(res.yield_)} x 100", s["% SE"])]
    return pd.DataFrame([{"ITEM": a, "EQ1": "=", "FORMULA": b, "WORK": c, "EQ2": "=", "VALUE": show(d)}
                         for a, b, c, d in rows], columns=list(SE_HEADINGS))


def page_blocks(state: str, year: str, prep: Prepared, sheet: pd.DataFrame, res: calc.EstimateResult, row: dict,
                ratios: dict, prepared_by: str) -> dict[str, list]:
    head = header_fields(state, year, prep, ratios, prepared_by)
    inter, inter_text = intermediate_page(res.districts, res)
    compiled = [("YIELD", show(res.yield_)), ("PLANNED", show(row["PLANNED"])),
                ("VARIANCE", show(res.variance_value)), ("ANALYSED", show(res.analysed)),
                ("AREA", show(res.area)), ("id", estimate_id(prep, year))]
    who = [("year", year), ("crop", ", ".join(prep.sel.crops)), ("season", prep.sel.season_name),
           ("sample", sample_name(prep.sel))]
    return {
        BD: [("title", "ESTIMATE BD"), ("fields", who, 4),
             ("table", prep.basic_data, {"headings": data.BD_CAPTIONS, "text": BD_TEXT})],
        AREA: [("title", "AREA SHEET"), ("fields", who, 4),
               ("fields", [(RATIO_LABELS[k].lower(), clean(ratios.get(k, ""))) for k in
                           ("CONVERSION_FACTOR", "DRIAGE_RATIO", "RECOVERY_RATIO")], 4), ("text", AREA_NOTE),
               ("table", sheet[AREA_SHOWN], {"headings": calc.SHEET_CAPTIONS,
                                             "text": ["CROPCODE", "DISTRICT", "MERGE_CODE"]})],
        INTER: [("title", "INTERMEDIATE TABLE"), ("fields", head, 4), ("table", inter, {"headings": INTER_HEADINGS}),
                ("text", inter_text)],
        VARIANCE: [("title", "Variance"), ("fields", head, 4),
                   ("table", variance_page(res.districts, res), {"headings": VARIANCE_HEADINGS, "numbered": True})],
        SE: [("title", "(%) S.E."), ("fields", head, 4), ("text", "CALCULATION OF (%) S.E."),
             ("table", se_page(res), {"headings": SE_HEADINGS})],
        COMPILED: [("title", "COMPILED DATA"), ("fields", header_fields(state, year, prep, ratios, prepared_by, True), 4),
                   ("fields", compiled, 2)],
    }
