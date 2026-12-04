"""6.2 estimate calculation — an exact port of ESTIMATE.accdb (README §6, Module 6.2).

Access chain reproduced here (form / query / report names in brackets):
  harvested experiments: selection with INSPSTATE = 1       [central harvest -> estimate1, Query1 -> table query]
  -> per district: total village, Σy, Σy², count of EXPT     [Copy Of Query2 -> prebasictable query]
     and per (DISTRICT, O/S): (Σy)²/n and n²                 [Query4 -> COL11NIJ2]
  -> AREA SHEET, one row per district with experiments: area, merge dist code / name, conversion factor,
     driage ratio, recovery ratio                             [form 'area estimate' on basictable query]
  -> merging: a row whose merge dist code is M gets district M's figures added; district M itself carries
     merge dist code '1' (its row becomes zero; its ratios were set to 0 by the form)
                                                              [variance, copy of merge, Copy of finalestimatequery]
  -> per district columns                                     [finalquery -> final table]
  -> reports INTERMEDIATE TABLE -> variance -> %se -> BASIC DATA (COMPILED DATA)

Rounding follows Access `Round` (round-half-even) = Python `round`. A division Access turns into an error
(division by zero) gives None here (Access stores Null).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

MERGED_AWAY = "1"                                  # merge dist code of a district merged into another
VILLAGE_CODES = {f"{k:02d}" for k in range(1, 31)}  # Query1 counts O/S '01' ... '30'

# area sheet = form 'area estimate' (internal column -> caption on the Access form)
SHEET_COLUMNS = ["CROPCODE", "DISTRICT", "DISTRICTNAME", "AREA", "EXPT", "MERGE_CODE", "MERGE_NAME",
                 "CONVERSION_FACTOR", "DRIAGE_RATIO", "RECOVERY_RATIO"]
SHEET_CAPTIONS = {"CROPCODE": "CROPCODE", "DISTRICT": "DISTRICT code", "DISTRICTNAME": "DISTRICT NAME",
                  "AREA": "area", "EXPT": "EXPT", "MERGE_CODE": "merge dist code",
                  "MERGE_NAME": "merge district name", "CONVERSION_FACTOR": "conversion factor",
                  "DRIAGE_RATIO": "driage ratio", "RECOVERY_RATIO": "recovery ratio"}
SHEET_NUMBERS = ["AREA", "CONVERSION_FACTOR", "DRIAGE_RATIO", "RECOVERY_RATIO"]
SHEET_RATIOS = ["CONVERSION_FACTOR", "DRIAGE_RATIO", "RECOVERY_RATIO"]

# final table (query finalquery)
DISTRICT_COLUMNS = ["DISTRICT", "DISTRICTNAME", "mdistric code", "mdistric name", "village", "netweight",
                    "netweight2", "expt", "area", "cf", "driage ratio", "recovery ratio", "ccf", "col11", "nij2",
                    "mi-1", "ni-mi", "i", "ai2/ni", "col9", "agreenyield", "dryyield", "avy*area", "col12", "check",
                    "col.11 term", "col.12 term"]
_SUMMED = ["village", "netweight", "netweight2", "expt", "col11", "nij2"]


def _nn(x):
    """NaN (how pandas stores a missing number) -> None, like an Access Null."""
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else x


def _round(x, n: int = 0):
    x = _nn(x)
    if x is None:
        return None
    v = round(float(x), n)
    return int(v) if n == 0 else v


def _div(a, b):
    a, b = _nn(a), _nn(b)
    if a is None or b is None or b == 0:
        return None
    return a / b


def _num(v) -> float:
    """Text or number -> float; blank / invalid / NaN -> 0."""
    try:
        f = float(str(v).strip()) if v is not None and str(v).strip() != "" else 0.0
    except ValueError:
        return 0.0
    return 0.0 if math.isnan(f) else f


def _number(v) -> float | None:
    """Text -> float; blank / invalid -> None."""
    try:
        f = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


@dataclass
class EstimateResult:
    districts: pd.DataFrame                     # final table (one row per area-sheet district)
    intermediate: dict                          # report INTERMEDIATE TABLE totals
    variance: dict                              # report variance: column totals (col.4 ... col.14) and checks
    se: dict                                    # report %se: Sb2, Sw2, Sb2-Sw2, Variance, Variance (dry), SE, % SE
    yield_: int | None
    variance_value: int | None
    se_value: float | None
    pct_se: float | None
    area: float
    analysed: int
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- per district from experiments
def district_stats(harvest: pd.DataFrame) -> pd.DataFrame:
    """Harvested experiments (DISTRICT, DISTRICTNAME, SELORDER, NETWEIGHT) -> one row per DISTRICT.

    total village (Copy Of Query2): the O/S codes '01'...'30' of the district with 1 or 2 experiments;
    col11 / nij2 (Query4, COL11NIJ2): Σ over the district's O/S of (Σy)² / n and n². As in Access the O/S is
    taken within the district over every selected sample and crop code.
    """
    cols = ["DISTRICT", "DISTRICTNAME", "village", "netweight", "netweight2", "expt", "col11", "nij2"]
    if harvest.empty:
        return pd.DataFrame(columns=cols)
    h = harvest.copy()
    if "DISTRICTNAME" not in h.columns:
        h["DISTRICTNAME"] = ""
    h["y"] = h["NETWEIGHT"].map(_num)
    h["y2"] = h["y"] ** 2
    vil = h.groupby(["DISTRICT", "SELORDER"])["y"].agg(["sum", "count"]).reset_index()
    vil["col11"] = vil["sum"] ** 2 / vil["count"]
    vil["nij2"] = vil["count"] ** 2
    vil["counted"] = vil["SELORDER"].isin(VILLAGE_CODES) & vil["count"].isin([1, 2])
    per_vil = vil.groupby("DISTRICT").agg(village=("counted", "sum"), col11=("col11", "sum"), nij2=("nij2", "sum"))
    per_exp = h.groupby("DISTRICT").agg(DISTRICTNAME=("DISTRICTNAME", "first"), netweight=("y", "sum"),
                                        netweight2=("y2", "sum"), expt=("y", "size"))
    out = per_exp.join(per_vil).reset_index()
    out["village"] = out["village"].astype(int)
    return out[cols]


# ---------------------------------------------------------------- area sheet checks
def check_sheet(sheet: pd.DataFrame) -> list[str]:
    """Entries the calculation cannot use (Access would give a wrong or blank result without saying so)."""
    errs = []
    codes = set(sheet["DISTRICT"])
    targets: dict[str, str] = {}
    for r in sheet.to_dict("records"):
        d, m = r["DISTRICT"], str(r.get("MERGE_CODE", "")).strip()
        bad = [SHEET_CAPTIONS[c] for c in SHEET_NUMBERS if _number(r.get(c, "")) is None
               and not (m == MERGED_AWAY and c in SHEET_RATIOS)]
        if bad:
            errs.append(f"District {d} {r['DISTRICTNAME']}: enter a number for {', '.join(bad)}")
        if m in ("", MERGED_AWAY):
            continue
        if m == d or m not in codes:
            errs.append(f"District {d}: merge dist code '{m}' is not another district of the area sheet")
        elif m in targets:
            errs.append(f"District {m} is merged into both {targets[m]} and {d}")
        else:
            targets[m] = d
    merged_away = {r["DISTRICT"] for r in sheet.to_dict("records") if str(r.get("MERGE_CODE", "")).strip() == MERGED_AWAY}
    for m, d in targets.items():
        if m not in merged_away:
            errs.append(f"District {m} is merged into {d} — enter merge dist code 1 on district {m} as well "
                        "(otherwise its experiments are counted twice)")
    for m in sorted(merged_away - set(targets)):
        errs.append(f"District {m} has merge dist code 1 but no district has {m} as merge dist code "
                    "(its experiments would be dropped)")
    return errs


# ---------------------------------------------------------------- final table (query finalquery)
def final_table(stats: pd.DataFrame, sheet: pd.DataFrame) -> pd.DataFrame:
    """Area-sheet rows + district figures -> Access `final table` (merging applied)."""
    st = {r["DISTRICT"]: r for r in stats.to_dict("records")}
    rows = []
    for r in sheet.to_dict("records"):          # Access `variance` = basictable query INNER JOIN COL11NIJ2
        s = st.get(r["DISTRICT"])
        if s is None:
            continue
        rows.append({"DISTRICT": r["DISTRICT"], "DISTRICTNAME": r["DISTRICTNAME"],
                     "mdistric code": str(r.get("MERGE_CODE", "")).strip(),
                     "mdistric name": str(r.get("MERGE_NAME", "")).strip(),
                     **{k: s[k] for k in _SUMMED}, "area": _number(r.get("AREA")),
                     "cf": _number(r.get("CONVERSION_FACTOR")), "driage ratio": _number(r.get("DRIAGE_RATIO")),
                     "recovery ratio": _number(r.get("RECOVERY_RATIO"))})
    variance = {r["DISTRICT"]: r for r in rows}
    out = []
    for v in rows:
        code = v["mdistric code"]
        m = variance.get(code) if code not in ("", MERGED_AWAY) else None      # copy of merge (LEFT JOIN)
        f = {"DISTRICT": v["DISTRICT"], "DISTRICTNAME": v["DISTRICTNAME"], "mdistric code": code,
             "mdistric name": v["mdistric name"], "driage ratio": v["driage ratio"],
             "recovery ratio": v["recovery ratio"]}
        if code == MERGED_AWAY:
            f.update({k: 0 for k in _SUMMED + ["area", "cf"]})
        else:
            f.update({k: _nn(v[k] or 0) + (_nn(m[k]) or 0 if m else 0) for k in _SUMMED})
            f["area"] = v["area"] if m is None or m["area"] is None else (v["area"] or 0) + m["area"]
            f["cf"] = v["cf"] if m is None or m["cf"] is None else (v["cf"] or 0) + m["cf"]
        n, vil, area = f["expt"], f["village"], f["area"]          # area None = Access Null (no area entered)
        sq = None if area is None else area ** 2
        f["ccf"] = (v["driage ratio"] or 0) * (v["recovery ratio"] or 0) * (f["cf"] or 0)
        f["mi-1"] = 0 if vil == 0 else vil - 1
        f["ni-mi"] = n - vil
        f["i"] = 0 if n == 0 else _round(_div(n ** 2 - f["nij2"], n * f["mi-1"]), 2)
        f["ai2/ni"] = 0 if n == 0 else _round(_div(sq, n))
        f["col9"] = 0 if n == 0 else _round(_div(None if sq is None else sq * f["nij2"],
                                                    None if f["i"] is None else n * f["i"]))
        f["agreenyield"] = 0 if n == 0 else _round(f["netweight"] / n)
        f["dryyield"] = 0 if n == 0 else _round(f["agreenyield"] * f["ccf"])
        f["avy*area"] = 0 if n == 0 else (None if area is None else f["dryyield"] * area)
        f["col12"] = 0 if n == 0 else _round(f["netweight"] ** 2 / n)
        f["check"] = 2 if n > 0 else 0
        out.append(f)
    df = pd.DataFrame(out, columns=[c for c in DISTRICT_COLUMNS if c not in ("col.11 term", "col.12 term")])
    key = pd.to_numeric(df["DISTRICT"], errors="coerce").fillna(9999)
    return df.assign(_k=key).sort_values("_k", kind="stable").drop(columns="_k").reset_index(drop=True)


# ---------------------------------------------------------------- reports
def compute(harvest: pd.DataFrame, sheet: pd.DataFrame) -> EstimateResult:
    return reports(final_table(district_stats(harvest), sheet))


def reports(ft: pd.DataFrame) -> EstimateResult:
    """final table -> the INTERMEDIATE TABLE, variance and %se reports."""
    ft = ft.copy()
    warnings = []
    tot = lambda c: float(pd.to_numeric(ft[c], errors="coerce").fillna(0).sum()) if not ft.empty else 0.0

    # report INTERMEDIATE TABLE: Text221 = Round(Σ avy*area / Σ area); AccessTotalsccf = Avg(ccf <> 0)
    sum_area, sum_avy = tot("area"), tot("avy*area")
    yield_ = _round(_div(sum_avy, sum_area))
    ccfs = [c for c in ft["ccf"] if _nn(c)]
    ccf_avg = sum(ccfs) / len(ccfs) if ccfs else None
    inter = {"Σ area": sum_area, "Σ avy*area": sum_avy, "Yield (kg/ha)": yield_, "Average CCF": ccf_avg}

    # report variance: col.11 (Text771 / running sum Text777) and col.12 (Text781 / Text785)
    sum_i, sum_check = tot("i"), tot("check")
    balanced = sum_i == sum_check
    terms = []
    for r in ft.to_dict("records"):
        if r["expt"] == 0 or balanced:
            terms.append(0)
        else:
            i = _nn(r["i"])
            a = _nn(r["ai2/ni"])
            terms.append(_round(_div(None if a is None else a * r["nij2"], r["expt"] * i if i is not None else None)))
    ft["col.11 term"] = terms
    ft["col.12 term"] = [0 if balanced else r for r in ft["netweight2"]]
    col11_term = float(sum(t for t in terms if t is not None))
    col12_term = 0.0 if balanced else tot("netweight2")
    var = {"col.4": tot("expt"), "col.5": tot("nij2"), "col.6": tot("mi-1"), "col.7": tot("ni-mi"), "col.8": sum_i,
           "col.9": sum_area, "col.10": tot("ai2/ni"), "col.11": col11_term, "col.12": col12_term,
           "col.13": tot("col11"), "col.14": tot("col12"), "check": sum_check}

    # report %se (Text0 ... Text6)
    sb2 = _round(_div(var["col.13"] - var["col.14"], var["col.6"]))
    not_applicable = var["col.12"] == 0
    sw2 = None if not_applicable else _round(_div(var["col.12"] - var["col.13"], var["col.7"]))
    diff = None if not_applicable or sb2 is None or sw2 is None else sb2 - sw2
    a2 = sum_area * sum_area
    if sb2 is None:
        v_green = None
    elif not_applicable:
        v_green = _round(_div(sb2 * var["col.10"], a2))
    else:
        v_green = None if sw2 is None else _round(_div(sw2 * var["col.10"] + diff * var["col.11"], a2))
    v_dry = None if v_green is None or ccf_avg is None else _round(v_green * ccf_avg * ccf_avg)
    se = None if v_dry is None or v_dry < 0 else round(math.sqrt(v_dry), 2)
    pct = None if se is None or not yield_ else round(se * 100 / yield_, 1)
    na = "Not Applicable"
    se_report = {"Sb2": sb2, "Sw2": na if not_applicable else sw2, "Sb2-Sw2": na if not_applicable else diff,
                 "Variance": v_green, "Variance (dry)": v_dry, "SE": se, "% SE": pct}
    if v_dry is None:
        warnings.append("Variance could not be calculated (a total is zero — check villages, areas and ratios)")
    return EstimateResult(ft.reindex(columns=DISTRICT_COLUMNS), inter, var, se_report, yield_, v_dry, se, pct,
                          sum_area, int(tot("expt")), warnings)
