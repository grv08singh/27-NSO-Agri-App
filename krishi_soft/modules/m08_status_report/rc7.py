"""Sub-module 8.1 — RC7 Preparation (README Module 8.1, §8 F34).

Inputs: the Master List (ML_<Year>.csv), the imported Sch20RC7.csv (Module 2) and the season's All_Est_Values.csv
(Module 7.1). For the selected season and each sample (ST) in Sch20RC7:
  1. NEXP   = Master List rows of the season, sample and crop (CROP_CD = CROP);
  2. rcvd   = Sch20RC7 rows of the season, sample and crop;
  3. NEXNR  = NEXP - rcvd;
  4. CONFAC = 10000 x Driage Ratio (Ginning Ratio for cotton) x Conversion Factor x Recovery Ratio of the row's
              estimate in All_Est_Values.csv;
then the cleaning steps of 01_RC_Cleaning_Script.py (cleaning.clean_rc7). The crop is the cleaned CROP: the
script's merge (55 -> 12, 57 -> 56, 52 -> 14) is applied before counting, so the merged crop gets one NEXP.
Saved: artifacts/a08_Generated_RC7/<State>/<Year>/<Season Name>/RC7.csv — Central rows, then State rows; the
input of 8.2 Tables and 8.3 Annexures. EXPTID and SRL are neither saved nor shown.
load_saved() reads that file back (the page shows it on arrival instead of generating again).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from krishi_soft.core import paths, repo
from krishi_soft.core.codes import clean, crop4, crop_cd, pad, strip_zeros
from krishi_soft.modules.m03_control_register.service import seasons  # noqa: F401  (Season panel list, as M3)
from krishi_soft.modules.m08_status_report.rc7_cleaning import CROP_MERGE, clean_rc7

SAMPLE_NAMES = {"1": "Central", "2": "State"}
APP_COLUMNS = ["CROPCODE", "UID", "TIMESTAMP"]          # added by Module 2; not part of the RC7 layout
NOT_SAVED = ["EXPTID", "SRL"]                          # left out of RC7.csv and of the screen (owner)
COUNT_COLUMNS = ["NEXP", "NEXNR", "CONFAC"]
SUMMARY_COLUMNS = ["SAMPLE", "CROP", "CROP_NM", "NEXP", "RECEIVED", "NEXNR", "CONFAC", "ESTIMATE"]
_MERGE = {str(k): str(v) for k, v in CROP_MERGE.items()}


class RC7Error(Exception):
    pass


@dataclass
class RC7Result:
    season: str
    season_name: str
    tables: dict[str, pd.DataFrame]             # sample name -> cleaned RC7 (text), shown per sample
    summary: pd.DataFrame                       # SUMMARY_COLUMNS
    saved: Path | None = None                   # <Season Name>/RC7.csv: every sample's rows
    warnings: list[str] = field(default_factory=list)
    loaded: bool = False                        # read back from RC7.csv (load_saved), not generated now


def sample_name(st: str) -> str:
    return SAMPLE_NAMES.get(strip_zeros(st), f"Sample {strip_zeros(st)}")


def merged_crop(code) -> str:
    """2-digit crop as the cleaning script leaves it (zero-stripped): '55' -> '12', '03' -> '3'."""
    c = strip_zeros(code)
    return _MERGE.get(c, c)


def _number(v) -> float | None:
    try:
        x = float(clean(v))
    except ValueError:
        return None
    return x if x == x else None


# ---------------------------------------------------------------- CONFAC
@dataclass
class _Estimate:
    samples: set[str]
    codes: set[str]
    crop: str
    confac: float | None
    label: str
    updated: str


def _estimates(est: pd.DataFrame, season: str) -> list[_Estimate]:
    out = []
    for r in est.to_dict("records"):
        if strip_zeros(r.get("SEASON", "")) != strip_zeros(season):
            continue
        cotton = "COTTON" in clean(r.get("CROP_NM", "")).upper() or clean(r.get("GINNING_RATIO", "")) != ""
        main = _number(r.get("GINNING_RATIO") if cotton else r.get("DRIAGE_RATIO"))
        cf, rr = _number(r.get("CONVERSION_FACTOR")), _number(r.get("RECOVERY_RATIO"))
        confac = None if main is None else round(10000 * main * (1 if cf is None else cf) * (1 if rr is None else rr), 4)
        samples = {strip_zeros(s) for s in clean(r.get("SAMPLES", "")).split(",") if clean(s)}
        codes = {crop4(c) for c in clean(r.get("CROPCODES", "")).split(",") if clean(c)}
        label = f"{clean(r.get('CROP_NM', ''))} · samples {clean(r.get('SAMPLES', ''))} · {clean(r.get('CROPCODES', ''))}"
        out.append(_Estimate(samples, codes, merged_crop(r.get("CROP_CD", "")), confac, label,
                             clean(r.get("UPDATED_ON", ""))))
    return out


def find_estimate(estimates: list[_Estimate], st: str, cropcode: str, crop: str) -> _Estimate | None:
    """The row's estimate: same sample (or combined '4', cotton) and its crop code; else the same 2-digit crop.
    Preferred: crop code listed, sample listed, fewest samples, latest UPDATED_ON."""
    st, code = strip_zeros(st), crop4(cropcode)
    found = [e for e in estimates if (st in e.samples or "4" in e.samples) and (code in e.codes or e.crop == crop)]
    if not found:
        return None
    found.sort(key=lambda e: e.updated, reverse=True)
    found.sort(key=lambda e: (code not in e.codes, st not in e.samples, len(e.samples)))
    return found[0]


def _crop_names(ml_s: pd.DataFrame) -> dict[str, str]:
    """merged crop -> first CROP_NM (else CROPNAME) of the season's Master List rows."""
    given = ml_s["CROP_CD"] if "CROP_CD" in ml_s.columns else pd.Series("", index=ml_s.index)
    crops = [merged_crop(c if clean(c) else crop_cd(code)) for c, code in zip(given, ml_s["CROPCODE"])]
    names: dict[str, str] = {}
    for cd, nm in zip(crops, ml_s["CROP_NM" if "CROP_NM" in ml_s.columns else "CROPNAME"]):
        names.setdefault(cd, clean(nm))
    return names


# ---------------------------------------------------------------- the saved RC7.csv
def load_saved(state: str, year: str, season: str) -> RC7Result | None:
    """RC7.csv of the season as saved by generate() (tables per sample + the crop summary rebuilt from its NEXP,
    NEXNR and CONFAC columns); None when the season has no RC7.csv yet."""
    ml = repo.load_masterlist(state, year)
    ml_s = ml[ml["SEASONCODE"].map(strip_zeros) == strip_zeros(season)] if not ml.empty else ml
    if ml_s.empty:
        return None
    season_name = clean(ml_s["SEASONNAME"].iat[0]) or str(season)
    path = paths.rc7_file(state, year, season_name)
    if not path.exists():
        return None
    rows = repo.load_cached(path)
    rows = rows.drop(columns=[c for c in NOT_SAVED if c in rows.columns])
    names = _crop_names(ml_s)
    tables, summary = {}, []
    st_col = rows["ST"].map(strip_zeros) if "ST" in rows.columns else pd.Series("1", index=rows.index)
    for st in sorted(st_col.unique(), key=lambda s: (len(s), s)):
        part = rows[st_col == st].reset_index(drop=True)
        name = sample_name(st)
        tables[name] = part
        crops = part["CROP"].map(strip_zeros) if "CROP" in part.columns else pd.Series("", index=part.index)
        for crop in sorted(crops.unique(), key=lambda c: (len(c), c)):
            g = part[crops == crop]
            confacs = sorted({clean(v) for v in g.get("CONFAC", pd.Series(dtype=str))} - {""},
                             key=lambda v: _number(v) or 0)
            summary.append({"SAMPLE": name, "CROP": pad(crop, 2), "CROP_NM": names.get(crop, ""),
                            "NEXP": clean(g["NEXP"].iat[0]) if "NEXP" in g.columns else "", "RECEIVED": len(g),
                            "NEXNR": clean(g["NEXNR"].iat[0]) if "NEXNR" in g.columns else "",
                            "CONFAC": ", ".join(confacs), "ESTIMATE": "(saved RC7.csv)"})
    return RC7Result(strip_zeros(season), season_name, tables, pd.DataFrame(summary, columns=SUMMARY_COLUMNS),
                     path, [], loaded=True)


# ---------------------------------------------------------------- generate
def generate(state: str, year: str, season: str) -> RC7Result:
    ml = repo.load_masterlist(state, year)
    if ml.empty:
        raise RC7Error(f"No Master List for {state} {year}")
    ml_s = ml[ml["SEASONCODE"].map(strip_zeros) == strip_zeros(season)]
    if ml_s.empty:
        raise RC7Error(f"Season {season} is not in the Master List")
    season_name = clean(ml_s["SEASONNAME"].iat[0]) or str(season)
    rc7 = repo.load_rc7(state, year)
    if rc7.empty:
        raise RC7Error("No Sch20RC7 imported for this state and year — run Module 2 first")
    rc7 = rc7[rc7["SESON"].map(strip_zeros) == strip_zeros(season)].copy()
    if rc7.empty:
        raise RC7Error(f"No Sch20RC7 rows for season {season} · {season_name}")

    states = ml["STATE"].map(lambda v: pad(v, 2))
    state_cd = int(states[states.str.isdigit()].mode().iat[0])
    warnings: list[str] = []
    est_rows = repo.load_cached(paths.all_est_values_file(state, year, season_name))   # all columns (GINNING_RATIO)
    estimates = _estimates(est_rows, season)
    if not estimates:
        warnings.append(f"No estimates saved for {season_name} (Module 7.1) — CONFAC is blank.")

    # steps 1 - 3: counts per sample + crop (merged crop codes)
    rc7["_ST"] = rc7["ST"].map(strip_zeros)
    rc7["_CROP"] = rc7["CROP"].map(merged_crop)
    given = ml_s["CROP_CD"] if "CROP_CD" in ml_s.columns else pd.Series("", index=ml_s.index)
    ml_crops = [merged_crop(c if clean(c) else crop_cd(code)) for c, code in zip(given, ml_s["CROPCODE"])]
    ml_key = pd.Series(list(zip(ml_s["SAMPLE"].map(strip_zeros), ml_crops)))
    nexp = ml_key.value_counts().to_dict()
    rcvd = rc7.groupby(["_ST", "_CROP"]).size().to_dict()
    rc7["NEXP"] = [nexp.get(k, 0) for k in zip(rc7["_ST"], rc7["_CROP"])]
    rc7["NEXNR"] = [nexp.get(k, 0) - rcvd[k] for k in zip(rc7["_ST"], rc7["_CROP"])]

    # step 4: CONFAC per row
    confac, used = [], {}
    cropcodes = rc7["CROPCODE"] if "CROPCODE" in rc7.columns else rc7["CROP"]
    for st, code, crop in zip(rc7["_ST"], cropcodes, rc7["_CROP"]):
        e = find_estimate(estimates, st, code, crop)
        confac.append("" if e is None or e.confac is None else e.confac)
        used.setdefault((st, crop), set()).add(e.label if e else "")
    rc7["CONFAC"] = confac

    names = _crop_names(ml_s)
    columns = [c for c in rc7.columns if c not in APP_COLUMNS and not c.startswith("_")]
    yr = int(year[:4])                           # start year, as in the NSO RC-7 data (2025-26 -> 2025)
    tables, summary = {}, []
    for st in sorted(rc7["_ST"].unique(), key=lambda s: (len(s), s)):
        part = rc7[rc7["_ST"] == st]
        if not st.isdigit():
            warnings.append(f"{len(part)} Sch20RC7 row(s) with ST '{st}' skipped.")
            continue
        cleaned = clean_rc7(part[columns], state_cd, int(season), int(st), yr)
        dropped = len(part) - len(cleaned)
        if dropped:
            warnings.append(f"{sample_name(st)}: {dropped} row(s) dropped (duplicates or STAT not {state_cd}).")
        cols = [c for c in columns + [c for c in cleaned.columns if c not in columns] if c not in NOT_SAVED]
        out = cleaned[cols].map(clean).reset_index(drop=True)
        name = sample_name(st)
        tables[name] = out
        no_est, no_ratio, over = [], [], []
        for crop in sorted(part["_CROP"].unique(), key=lambda c: (len(c), c)):
            g = part[part["_CROP"] == crop]
            confacs = sorted({clean(v) for v in g["CONFAC"]} - {""}, key=float)
            labels = sorted(used.get((st, crop), set()) - {""})
            summary.append({"SAMPLE": name, "CROP": pad(crop, 2), "CROP_NM": names.get(crop, ""),
                            "NEXP": int(g["NEXP"].iat[0]), "RECEIVED": len(g), "NEXNR": int(g["NEXNR"].iat[0]),
                            "CONFAC": ", ".join(confacs), "ESTIMATE": "; ".join(labels) or "— none —"})
            if not labels:
                no_est.append(pad(crop, 2))
            elif not confacs:
                no_ratio.append(pad(crop, 2))
            if int(g["NEXNR"].iat[0]) < 0:
                over.append(pad(crop, 2))
        if estimates and no_est:
            warnings.append(f"{name}: no estimate in All_Est_Values.csv for crop(s) {', '.join(no_est)} — CONFAC blank.")
        if no_ratio:
            warnings.append(f"{name}: estimate without a driage / ginning ratio for crop(s) {', '.join(no_ratio)} — "
                            f"CONFAC blank.")
        if over:
            warnings.append(f"{name}: more schedules received than planned (NEXNR < 0) for crop(s) {', '.join(over)}.")
    saved = None
    if tables:                                   # one file: Central rows, then State rows
        rows = pd.concat(tables.values(), ignore_index=True)
        saved = repo.save(rows, paths.rc7_file(state, year, season_name))
    summary_df = pd.DataFrame(summary, columns=SUMMARY_COLUMNS)
    return RC7Result(strip_zeros(season), season_name, tables, summary_df, saved, warnings)
