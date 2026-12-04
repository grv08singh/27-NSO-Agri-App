"""6.4 T-test — service (no tkinter). README §6, Module 6.4.

Port of the sheets comb('c) / comb('S) / pool(p) ("INTERMEDIATE TABLE 4") of the T-test workbooks in
test-data/04_estimate/T-test and Confidential:

  combined (double-fold, one 6.2 estimate per variety):  Y = Σ(Yi·Ai) / ΣAi          V = Σ(Vi·Ai²) / (ΣAi)²
  single-fold (one variety, or one combined estimate):   Y = Y1                       V = V1
  pooled (Central c + State s):                           Y = (Yc·Vs + Ys·Vc)/(Vc+Vs)  V = Vc·Vs/(Vc+Vs)
  S.E. = √V (2 dec.)   % S.E. = S.E.·100 / Y (2 dec.)    Y, V rounded to whole numbers
  t = |round((Y1 − Y2) / √(V1 + V2), 2)|, significant when t > 1.96; CES variance = (CES yield · CES %SE / 100)²
Rounding = Excel ROUND (half away from zero). The sheets T-test Central / State / Pooled are laid out as comb('c),
comb('S) and pool(p) (ttest_sheets.py), single- or double-fold.
"""
from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from krishi_soft.core import paths
from krishi_soft.core.codes import clean
from krishi_soft.core.years import shift_label
from krishi_soft.modules.m06_estimates import done, excel, store, ttest_sheets
from krishi_soft.modules.m06_estimates.info import SHEET_ORDER
from krishi_soft.modules.m06_estimates.selection import crop_groups, crops as season_crops, state_code

T_LIMIT = 1.96
SAMPLES = {"1": "Central", "2": "State"}
NA = "N.A."


def _f(v) -> float | None:
    try:
        f = float(clean(v))
        return None if math.isnan(f) else f
    except (ValueError, TypeError):
        return None


def xround(x: float, places: int = 0) -> float:
    """Excel ROUND: half away from zero (the T-test workbooks are Excel sheets)."""
    q = Decimal(1).scaleb(-places)
    return float(Decimal(repr(float(x))).quantize(q, rounding=ROUND_HALF_UP))


def t_value(y1, v1, y2, v2) -> float | None:
    y1, v1, y2, v2 = _f(y1), _f(v1), _f(y2), _f(v2)
    if None in (y1, v1, y2, v2) or v1 + v2 <= 0:
        return None
    return abs(xround((y1 - y2) / math.sqrt(v1 + v2), 2))


def significance(t: float | None) -> str:
    return NA if t is None else ("Significant" if t > T_LIMIT else "Insignificant")


def se_pct(y, v) -> tuple[float | None, float | None]:
    y, v = _f(y), _f(v)
    if y is None or v is None or v < 0:
        return None, None
    se = xround(math.sqrt(v), 2)
    return se, (xround(se * 100 / y, 2) if y else None)


@dataclass
class Test:
    name: str
    current: float | None
    current_var: float | None
    other: float | None
    other_var: float | None
    t: float | None

    @property
    def result(self) -> str:
        return significance(self.t)


@dataclass
class SampleEstimate:
    sample: str                          # Central / State / Pooled
    fold: str                            # single / double / n-fold / pooled
    parts: pd.DataFrame                  # the 6.2 rows used (CROPCODES, YIELD, VARIANCE, AREA, PLANNED, ANALYSED)
    yield_: float | None
    variance: float | None
    se: float | None
    pct_se: float | None
    area: float | None
    planned: int
    analysed: int
    tests: list[Test] = field(default_factory=list)


@dataclass
class TTestResult:
    state: str
    year: str
    season: str
    season_name: str
    crop_cd: str
    crop_nm: str
    varieties: list[str]
    estimates: dict[str, SampleEstimate]           # Central / State / Pooled (present ones)
    inputs: dict[str, str]                         # CES and previous-year values used
    warnings: list[str] = field(default_factory=list)
    workbook_extra: dict = field(default_factory=dict)       # header, names, ces, prev — for the sheets
    workbook: Path | None = None


# ---------------------------------------------------------------- combining 6.2 rows
def _num(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce")


def choose_parts(rows: pd.DataFrame, varieties: list[str]) -> tuple[pd.DataFrame, str, str]:
    """6.2 rows of one sample -> (rows used, fold, problem). Double-fold when the crop has two varieties and a
    6.2 estimate exists for each; single-fold for one variety, or one estimate covering all varieties."""
    singles = {r["CROPCODES"]: r for r in rows.to_dict("records") if r["CROPCODES"] in varieties}
    together = rows[rows["CROPCODES"] == ",".join(varieties)]
    if len(varieties) > 1 and all(v in singles for v in varieties):
        fold = "double" if len(varieties) == 2 else f"{len(varieties)}-fold"
        return pd.DataFrame([singles[v] for v in varieties]), fold, ""
    if len(together):
        return together.tail(1), "single", ""
    if len(varieties) == 1 and varieties[0] in singles:
        return pd.DataFrame([singles[varieties[0]]]), "single", ""
    if singles:
        miss = [v for v in varieties if v not in singles]
        return pd.DataFrame(), "", f"no 6.2 estimate for crop code(s) {', '.join(miss)}"
    return pd.DataFrame(), "", "no 6.2 estimate"


def combine(parts: pd.DataFrame, sample: str, fold: str) -> SampleEstimate:
    y, v, a = _num(parts, "YIELD"), _num(parts, "VARIANCE"), _num(parts, "AREA")
    planned, analysed = int(_num(parts, "PLANNED").fillna(0).sum()), int(_num(parts, "ANALYSED").fillna(0).sum())
    if fold == "single":
        Y, V, A = y.iat[0], v.iat[0], a.iat[0]
        Y = None if pd.isna(Y) else xround(Y)
        V = None if pd.isna(V) else xround(V)
    else:
        A = a.sum()
        ok = not (y.isna().any() or v.isna().any() or a.isna().any()) and A > 0
        Y = xround((y * a).sum() / A) if ok else None                  # ROUND((C11*C15+F11*F15)/(C15+F15),0)
        V = xround((v * a * a).sum() / (A * A)) if ok else None        # ROUND((C13*C15²+F13*F15²)/(C15+F15)²,0)
    se, pct = se_pct(Y, V)
    return SampleEstimate(sample, fold, parts, Y, V, se, pct, None if pd.isna(A) else float(A), planned, analysed)


def pooled(c: SampleEstimate, s: SampleEstimate) -> SampleEstimate | None:
    if None in (c.yield_, c.variance, s.yield_, s.variance) or c.variance + s.variance <= 0:
        return None
    Y = xround((c.yield_ * s.variance + s.yield_ * c.variance) / (c.variance + s.variance))
    V = xround(c.variance * s.variance / (c.variance + s.variance))
    se, pct = se_pct(Y, V)
    return SampleEstimate("Pooled", "pooled", pd.DataFrame(), Y, V, se, pct, c.area if c.area else s.area,
                          c.planned + s.planned, c.analysed + s.analysed)


def add_tests(est: dict[str, SampleEstimate], prev: dict, ces_y, ces_v) -> None:
    """Pooled from Central and State, then the T-tests of each estimate (as the sheets): current vs previous,
    current vs CES, and for Pooled Central vs State."""
    if "Central" in est and "State" in est:
        p = pooled(est["Central"], est["State"])
        if p:
            est["Pooled"] = p
    for name, e in est.items():
        py, pv = prev.get(name, (None, None))
        e.tests.append(Test(f"Current {name} vs Previous", e.yield_, e.variance, py, pv,
                            t_value(e.yield_, e.variance, py, pv)))
        e.tests.append(Test(f"Current {name} vs CES", e.yield_, e.variance, ces_y, ces_v,
                            t_value(e.yield_, e.variance, ces_y, ces_v)))
    if "Pooled" in est:
        c, s = est["Central"], est["State"]
        est["Pooled"].tests.append(Test("Central vs State", c.yield_, c.variance, s.yield_, s.variance,
                                        t_value(c.yield_, c.variance, s.yield_, s.variance)))


def sheet_inputs(names: dict, prev: dict, ces_y, ces_se, ces_year, ces_v, header: dict) -> dict:
    return {"names": names, "prev": prev, "ces": {"yield": ces_y, "pct": ces_se, "year": ces_year or None,
                                                  "var": ces_v}, "header": header}


# ---------------------------------------------------------------- run
def run(state: str, year: str, season: str, season_name: str, crop_cd: str) -> TTestResult:
    groups = {cd: (nm, codes) for cd, nm, codes in crop_groups(state, year, season)}
    if crop_cd not in groups:
        raise ValueError(f"Crop {crop_cd} is not in the Master List of season {season}")
    crop_nm, varieties = groups[crop_cd]
    rows = store.load_estimate_rows(state, year, season_name)
    rows = rows[(rows["SEASON"] == season) & (rows["CROP_CD"] == crop_cd)]
    if rows.empty:
        raise ValueError(f"No estimate in All_Est_Values.csv for crop {crop_cd} {crop_nm} — run 6.2 Prepare Estimate "
                         "for its crop codes and samples first")
    warnings, est = [], {}
    for code, name in SAMPLES.items():
        parts, fold, problem = choose_parts(rows[rows["SAMPLES"] == code], varieties)
        if problem:
            warnings.append(f"{name}: {problem} — {name} T-test not done")
            continue
        est[name] = combine(parts, name, fold)

    # inputs: previous year (previous All_Crops.csv), CES (6.3: this year or the latest of the 5 years before)
    prev_csv = store.all_crops(state, shift_label(year, -1), season_name)
    ces_yield, ces_pct, ces_year = store.latest_ces(state, year, season, season_name, crop_cd)
    ces_y, ces_se = _f(ces_yield), _f(ces_pct)
    ces_v = (ces_y * ces_se / 100) ** 2 if ces_y is not None and ces_se is not None else None
    inputs = {"CES yield": ces_yield, "CES % S.E.": ces_pct, "CES reference year": ces_year, "CES variance": ces_v}
    if not ces_yield:
        warnings.append("No CES yield in 6.3 Information Accompanying (this year or the 5 years before) — CES "
                        "tests not available (N.A.)")
    prev = {}
    for name in ("Central", "State", "Pooled"):
        r = store.crop_row(prev_csv, season, crop_cd, name)
        var = _f(r.get("VARIANCE"))
        if var is None and _f(r.get("YIELD")) is not None and _f(r.get("PCT_SE")) is not None:
            var = (_f(r.get("YIELD")) * _f(r.get("PCT_SE")) / 100) ** 2          # typed in 6.3 as yield(%SE)
        prev[name] = (_f(r.get("YIELD")), var)
        inputs[f"Previous yield ({name})"] = r.get("YIELD", "")
        inputs[f"Previous variance ({name})"] = "" if var is None else round(var)
    add_tests(est, prev, ces_y, ces_v)
    res = TTestResult(state, year, season, season_name, crop_cd, crop_nm, varieties, est, inputs, warnings)
    table = season_crops(state, year, season)
    by = [clean(x) for x in rows["PREPARED_BY"] if clean(x)] if "PREPARED_BY" in rows.columns else []
    res.workbook_extra = sheet_inputs(dict(zip(table["CROPCODE"], table["CROPNAME"])), prev, ces_y, ces_se,
                                      ces_year, ces_v, {"state": state, "year": year, "crop": crop_nm,
                                                        "season": season_name, "prepared_by": by[-1] if by else ""})
    if est:
        _save(res)
    return res


# ---------------------------------------------------------------- tables + save
def show(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return NA
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else f"{v:.4f}".rstrip("0").rstrip(".")
    return str(v) if str(v) != "" else NA


def _test(t: Test | None) -> dict:
    if t is None:
        return {"y1": None, "y2": None, "v1": None, "v2": None, "t": None, "sign": NA, "result": NA}
    r0 = lambda v: None if v is None else xround(v)                  # the sheets show variances as whole numbers
    return {"y1": t.current, "y2": t.other, "v1": r0(t.current_var), "v2": r0(t.other_var), "t": t.t,
            "sign": NA if t.t is None else (">" if t.t > T_LIMIT else "<"), "result": t.result}


def sheet_form(res: TTestResult, name: str):
    """The sheet T-test <name> as a Form (screen and Excel): comb('c) / comb('S) or pool(p)."""
    e, x = res.estimates[name], res.workbook_extra
    if name == "Pooled":
        c, s = res.estimates["Central"], res.estimates["State"]
        return ttest_sheets.pool_form({
            "header": x["header"], "central": (c.yield_, c.variance), "state": (s.yield_, s.variance),
            "yield": e.yield_, "variance": e.variance, "se": e.se, "pct": e.pct_se,
            "tests": {"prev": _test(e.tests[0]), "ces": _test(e.tests[1]), "cs": _test(e.tests[2])}}, show)
    parts = []
    for p in e.parts.to_dict("records"):
        codes = p["CROPCODES"].split(",")
        label = " + ".join(x["names"].get(cd, cd) for cd in codes)
        parts.append((label, _f(p["YIELD"]), _f(p["VARIANCE"]), _f(p["AREA"])))
    ces = x["ces"]
    pv = x["prev"]
    return ttest_sheets.comb_form({
        "header": x["header"], "sample": name, "fold": e.fold, "parts": parts,
        "ces": {"yield": ces["yield"], "pct": ces["pct"], "year": ces["year"],
                "var": None if ces["var"] is None else xround(ces["var"])},
        "planned": e.planned, "analysed": e.analysed,
        "prev": _round_pair(pv.get(name)), "prev_pooled": _round_pair(pv.get("Pooled")),
        "yield": e.yield_, "variance": e.variance, "se": e.se, "pct": e.pct_se,
        "tests": {"prev": _test(e.tests[0]), "ces": _test(e.tests[1])}}, show)


def _round_pair(p) -> tuple:
    y, v = p if p else (None, None)
    return y, (None if v is None else xround(v))


def _save(res: TTestResult) -> None:
    st = state_code(res.state, res.year)
    rows = []
    for name, e in res.estimates.items():
        code = store.SAMPLE_CODES[name]
        r = {"ID": store.make_id(st, res.year, res.season, code, res.crop_cd), "STATE_CODE": st, "STATE": res.state,
             "YEAR": res.year, "SEASON_CODE": res.season, "SEASON": res.season_name, "SAMPLE_CODE": code,
             "SAMPLE": name, "CROP_CD": res.crop_cd, "CROP_NM": res.crop_nm, "YIELD": e.yield_, "PCT_SE": e.pct_se,
             "VARIANCE": e.variance, "AREA": e.area, "PLANNED": e.planned, "ANALYSED": e.analysed, "SE": e.se,
             "FOLD": e.fold, "SOURCE": "6.4 T-test"}
        for key, t in zip(("PREV", "CES", "CS"), e.tests):
            r[f"T_{key}"], r[f"SIG_{key}"] = t.t, t.result
        rows.append(r)
    store.update_crop_rows(res.state, res.year, res.season_name, rows)
    pages = {f"T-test {name}": [("form", sheet_form(res, name))] for name in res.estimates}
    res.workbook = excel.write_sheets(paths.crop_workbook_file(res.state, res.year, res.season_name, res.crop_cd,
                                                                res.crop_nm),
                                      pages, order=SHEET_ORDER)
    if res.estimates:                                     # locked in 6.4 until the 6.2 output changes (F47)
        done.mark_ttest(res.state, res.year, res.season, res.season_name, res.crop_cd, res.workbook, list(pages))
