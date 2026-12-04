"""CSV files of Module 6 (artifacts/a06_2_Estimates/<State>/<Year>/<Season Name>/).

All_Est_Values.csv   one row per 6.2 estimate, unique on ALL_EST_KEY                         (6.2 -> 6.4)
CropWise_District_Area.csv  area of each CROPCODE + DISTRICT typed on the 6.2 area sheet, reused     (6.2)
All_Crops.csv        one row per crop estimate: SEASON_CODE + CROP_CD + SAMPLE (Central / State / Pooled), ID
                     State_Year_Season_Sample_CropCode; 6.4 fills the estimate and T-test columns, 6.3 the
                     Information Accompanying columns (IA_<count>, dates, prepared by) and CES_yield / CES_%SE
                                                                                                (6.3 -> 6.5)
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from krishi_soft.core import paths, repo
from krishi_soft.core.codes import clean, crop4, pad
from krishi_soft.core.years import shift_label

ALL_EST_KEY = ["STATE", "YEAR", "SEASON", "CROP_CD", "SAMPLES", "CROPCODES"]
ALL_EST_COLUMNS = ALL_EST_KEY[:3] + ["SEASONNAME", "STATENAME"] + ALL_EST_KEY[3:] + [
    "CROP_NM", "YIELD", "VARIANCE", "AREA", "PLANNED", "ANALYSED", "SE", "PCT_SE", "REJECTED",
    "DRIAGE_RATIO", "RECOVERY_RATIO", "CONVERSION_FACTOR", "PREPARED_BY", "UPDATED_ON"]
AREA_COLUMNS = ["CROPCODE", "DISTRICT", "DISTRICTNAME", "AREA", "UPDATED_ON"]       # key CROPCODE + DISTRICT
AREA_TEXT = ["CROPCODE", "DISTRICT"]                                    # written as Excel text: ="0311"
SAMPLE_CODES = {"Central": "1", "State": "2", "Pooled": "3"}       # SAMPLE of an estimate row -> code in the ID
CROPS_KEY = ["SEASON_CODE", "CROP_CD", "SAMPLE"]
CES_YIELD, CES_PCT_SE = "CES_yield", "CES_%SE"
ESTIMATE_COLUMNS = ["STATE_CODE", "YEAR", "SEASON_CODE", "CROP_CD", "CROP_NM", "YIELD", "PCT_SE", "VARIANCE", "AREA",
                    "PLANNED", "ANALYSED"]                        # the columns asked for in the brief (6.4)
CROPS_COLUMNS = (["ID", "STATE_CODE", "STATE", "YEAR", "SEASON_CODE", "SEASON", "SAMPLE_CODE", "SAMPLE", "CROP_CD",
                  "CROP_NM", "YIELD", "PCT_SE", "VARIANCE", "SE", "AREA", "PLANNED", "ANALYSED", "FOLD",
                  "T_PREV", "SIG_PREV", "T_CES", "SIG_CES", "T_CS", "SIG_CS", CES_YIELD, CES_PCT_SE,
                  "PREPARED_BY", "DUE_DATE", "SUBMISSION_DATE"])  # + IA_<count> columns of 6.3, SOURCE, UPDATED_ON


def now() -> str:
    return f"{datetime.now():%Y-%m-%d %H:%M:%S}"


def fmt(v) -> str:
    """Number -> text for CSVs ('' for None, no trailing .0)."""
    if v is None:
        return ""
    if isinstance(v, float):
        if v != v:                                              # NaN
            return ""
        return str(int(v)) if v.is_integer() else f"{v:.8f}".rstrip("0").rstrip(".")
    return clean(v)


def upsert(path: Path, rows: list[dict], key: list[str], columns: list[str]) -> pd.DataFrame:
    """Replace the rows with the same key (or add them); file keeps any extra columns."""
    old = repo.load_cached(path)
    new = pd.DataFrame([{k: fmt(v) for k, v in r.items()} for r in rows])
    cols = list(dict.fromkeys(columns + list(old.columns) + list(new.columns)))
    old = old.reindex(columns=cols, fill_value="")
    new = new.reindex(columns=cols, fill_value="")
    if not old.empty:
        keys = set(map(tuple, new[key].astype(str).values.tolist()))
        old = old[[tuple(r) not in keys for r in old[key].astype(str).values.tolist()]]
    out = pd.concat([old, new], ignore_index=True) if not old.empty else new
    repo.save(out, path)
    return out


# ---------------------------------------------------------------- All_Est_Values.csv
def save_estimate_row(state: str, year: str, season_name: str, row: dict) -> Path:
    path = paths.all_est_values_file(state, year, season_name)
    upsert(path, [{**row, "UPDATED_ON": now()}], ALL_EST_KEY, ALL_EST_COLUMNS)
    return path


def load_estimate_rows(state: str, year: str, season_name: str) -> pd.DataFrame:
    return repo.load_cached(paths.all_est_values_file(state, year, season_name)).reindex(
        columns=ALL_EST_COLUMNS, fill_value="")


# ---------------------------------------------------------------- CropWise_District_Area.csv
def area_sheet(state: str, year: str, season_name: str, cropcode: str, districts: pd.DataFrame) -> pd.DataFrame:
    """DISTRICT, DISTRICTNAME, AREA (saved for CROPCODE + DISTRICT), MERGE_CODE, MERGE_NAME (blank) for `districts`
    (DISTRICT, DISTRICTNAME) — Access `areabasictablequery`: the area is remembered, the sheet asks to check it."""
    saved = _area_file(state, year, season_name)
    saved = saved[(saved["CROPCODE"] == crop4(cropcode)) & (saved["AREA"].map(clean) != "")]
    area = dict(zip(saved["DISTRICT"], saved["AREA"]))                  # the latest row of a district wins
    out = districts[["DISTRICT", "DISTRICTNAME"]].copy()
    out["AREA"] = [area.get(pad(d, 2), "") for d in out["DISTRICT"]]
    out["MERGE_CODE"] = ""
    out["MERGE_NAME"] = ""
    return out.reset_index(drop=True)


def save_area_sheet(state: str, year: str, season_name: str, cropcode: str, sheet: pd.DataFrame) -> Path:
    """The area of every district of the sheet, replacing the rows of the same CROPCODE + DISTRICT."""
    path = paths.district_area_file(state, year, season_name)
    rows = pd.DataFrame([{"CROPCODE": crop4(cropcode), "DISTRICT": pad(r["DISTRICT"], 2), "DISTRICTNAME": r["DISTRICTNAME"],
                          "AREA": clean(r["AREA"]), "UPDATED_ON": now()} for r in sheet.to_dict("records")],
                        columns=AREA_COLUMNS)
    old = _area_file(state, year, season_name)
    keys = set(zip(rows["CROPCODE"], rows["DISTRICT"]))
    old = old[[k not in keys for k in zip(old["CROPCODE"], old["DISTRICT"])]]
    out = pd.concat([old, rows], ignore_index=True).sort_values(["CROPCODE", "DISTRICT"], kind="stable")
    for c in AREA_TEXT:                         # Excel keeps 0311 and 05 as text
        out[c] = out[c].map(excel_text)
    repo.save(out.reset_index(drop=True), path)
    return path


def excel_text(v) -> str:
    """A code as Excel text in a CSV: ="0311" (Excel shows 0311, not 311)."""
    v = plain_text(v)
    return f'="{v}"' if v else ""


def plain_text(v) -> str:
    """="0311" -> 0311 (also a code saved back by Excel without the formula)."""
    v = clean(v)
    return v[2:-1] if v.startswith('="') and v.endswith('"') else v


def _area_file(state: str, year: str, season_name: str) -> pd.DataFrame:
    df = repo.load_cached(paths.district_area_file(state, year, season_name)).reindex(columns=AREA_COLUMNS,
                                                                                       fill_value="").copy()
    for c in AREA_TEXT:
        df[c] = df[c].map(plain_text)
    df["CROPCODE"] = df["CROPCODE"].map(crop4)      # 311 -> 0311, 5 -> 05 (codes edited in Excel lose zeros)
    df["DISTRICT"] = df["DISTRICT"].map(lambda d: pad(d, 2))
    return df


# ---------------------------------------------------------------- All_Crops.csv
def _number(v) -> bool:
    try:
        return float(clean(v)) == float(clean(v))
    except ValueError:
        return False


def make_id(state_code: str, year: str, season: str, sample_code: str, crop_cd: str) -> str:
    """ID[State_Year_Season_Sample_CropCode(2-digit)], e.g. 33_2025-26_1_3_03."""
    return "_".join(clean(x) for x in (state_code, year, season, sample_code, crop_cd))


def all_crops(state: str, year: str, season_name: str) -> pd.DataFrame:
    df = repo.load_cached(paths.all_crops_file(state, year, season_name))
    return df.reindex(columns=list(dict.fromkeys(CROPS_COLUMNS + list(df.columns))), fill_value="")


def crop_rows(df: pd.DataFrame, season: str, crop_cd: str) -> pd.DataFrame:
    if df.empty:
        return df
    return df[(df["SEASON_CODE"] == clean(season)) & (df["CROP_CD"] == clean(crop_cd))]


def crop_row(df: pd.DataFrame, season: str, crop_cd: str, sample: str) -> dict:
    """The row of one estimate (SAMPLE = Central / State / Pooled); {} if missing."""
    d = crop_rows(df, season, crop_cd)
    d = d[d["SAMPLE"] == sample] if not d.empty else d
    return d.iloc[-1].to_dict() if len(d) else {}


def ces_of(df: pd.DataFrame, season: str, crop_cd: str, sample: str = "") -> tuple[str, str]:
    """(CES_yield, CES_%SE) of a crop: the row of `sample` when it has them, else any row of the crop."""
    d = crop_rows(df, season, crop_cd)
    if d.empty:
        return "", ""
    d = d[d[CES_YIELD].map(clean) != ""]
    if d.empty:
        return "", ""
    own = d[d["SAMPLE"] == sample]
    r = (own if len(own) else d).iloc[-1]
    return clean(r[CES_YIELD]), clean(r[CES_PCT_SE])


def latest_ces(state: str, year: str, season: str, season_name: str, crop_cd: str, sample: str = "Pooled",
               back: int = 5) -> tuple[str, str, str]:
    """(CES_yield, CES_%SE, reference year): this year's when entered, else the latest of the `back` years before
    (the DETAILS ON YIELD RATE table of 6.3)."""
    for i in range(back + 1):
        y = shift_label(year, -i)
        ces = ces_of(all_crops(state, y, season_name), season, crop_cd, sample)
        if _number(ces[0]):                               # 'NA' = not available that year
            return ces[0], ces[1], y
    return "", "", ""


def update_crop_rows(state: str, year: str, season_name: str, rows: list[dict]) -> Path:
    """Write the given columns of estimate rows (key SEASON_CODE + CROP_CD + SAMPLE) into All_Crops.csv: an
    existing row keeps its other columns (6.3, 6.4 each fill their own); a new row is added."""
    path = paths.all_crops_file(state, year, season_name)
    df = repo.load_cached(path)
    df = df.reindex(columns=list(dict.fromkeys(CROPS_COLUMNS + list(df.columns))), fill_value="").copy()
    for r in rows:
        r = {k: fmt(v) for k, v in {**r, "UPDATED_ON": now()}.items()}
        for c in r:
            if c not in df.columns:
                df[c] = ""
        hit = (df["SEASON_CODE"] == r["SEASON_CODE"]) & (df["CROP_CD"] == r["CROP_CD"]) & (df["SAMPLE"] == r["SAMPLE"])
        if hit.any():
            for c, v in r.items():
                df.loc[hit, c] = v
        else:
            df = pd.concat([df, pd.DataFrame([r]).reindex(columns=df.columns, fill_value="")], ignore_index=True)
    order = {s: i for i, s in enumerate(SAMPLE_CODES)}
    df = df.assign(_s=df["SAMPLE"].map(lambda s: order.get(s, 9))).sort_values(
        ["SEASON_CODE", "CROP_CD", "_s"], kind="stable").drop(columns="_s")
    repo.save(df.reset_index(drop=True), path)
    return path
