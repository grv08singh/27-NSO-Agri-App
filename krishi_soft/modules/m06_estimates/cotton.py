"""Module 6 for cotton — service (no tkinter). README §6, Module 6 Cotton.

Port of test-data/04_estimate/Cotton-4-picking/KH_4_Picking_Cotton_Estimate.xlsx (its sheets cal, Cotton, info(p),
T-test, conf(p)). Cotton is estimated for all its crop codes together (COTTON_A and COTTON_B of the season) and both
samples together ("Combined", sample code 4); 6.2 Submit runs the whole of Module 7.

Plots:   A-type (COTTON_A codes): x = weight of the first 2 or 4 pickings ("2-picking" / "4-picking"), y = weight of
         all pickings (Sch20Block5p2 SRL 1.. and the 'Total' row 99, kg -> g); B-type (COTTON_B): one weight, all
         pickings. A plot without weights is m (missed, STAGIN 2), l (lost, 3), r (rejected) or nr (not received).
Formulas (sheet Cotton, Excel ROUND): x̄ = Σx/na, ȳ = Σy/na, R = ȳ/x̄, X̄ = (Σx + Σxb)/(na + nb), SXx, SYy, SXY,
         S²x, S²y, S²xy, r, t; ratio  yR = R·X̄, V(yR); regression  y(RT) = ȳ + S²xy(X̄ − x̄)/S²x, V(yRT);
         lint = estimate × composite conversion factor (ginning ratio × conversion factor), variance × factor²;
         the method with the lower % S.E. is the estimate (sheet T-test).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import pandas as pd

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.codes import clean, strip_zeros
from krishi_soft.core.years import shift_label
from krishi_soft.modules.m06_estimates import data, info, selection, store
from krishi_soft.modules.m06_estimates.selection import SAMPLE_NAMES, crops as season_crops, state_code
from krishi_soft.modules.m06_estimates.ttest import T_LIMIT, xround

COTTON = "COTTON"
SAMPLE, SAMPLE_CODE = "Combined", "4"
PICKINGS = (2, 4)
MISSED, LOST, REJECTED, NR = "m", "l", "r", "nr"
BLOCK = "Sch20Block5p2"
TOTAL_SRL = 99
NA = "N.A."
# Prev_year_details: entry key -> cell (the sheet's skin-coloured input cells, + conversion factor / driage ratio)
PREV_CELLS = {"PREPARED_BY": "E6", "CF": "E10", "GR": "E11", "DR": "E12", "CES_YIELD": "E13", "CES_SE": "E14",
              "CES_YEAR": "E15", "PRE_YIELD": "E17", "PRE_VAR": "E18"}
for _i, _r in enumerate(range(25, 30), start=1):
    PREV_CELLS.update({f"YE{_i}": f"D{_r}", f"IY{_i}": f"E{_r}", f"IS{_i}": f"F{_r}", f"CY{_i}": f"G{_r}",
                       f"CS{_i}": f"H{_r}"})
PREV_COUNTS = {"PLANNED": "D34", "ANALYSED": "E34", "MISSED": "F34", "LOST": "G34", "REJECTED": "H34", "NR": "I34",
               "B0_1000": "D36", "B1001_5000": "E36", "B5001_10000": "F36", "B10001_15000": "G36",
               "B15001_20000": "H36", "B20001_25000": "I36", "B_ABOVE_25000": "J36",
               "IRR": "D38", "HY": "E38", "FERT": "F38", "MANURE": "G38", "PEST": "H38",
               "GOOD": "D40", "NORMAL": "E40", "BELOW_NORMAL": "F40", "DAMAGED": "H40",
               "HEAVY_RAIN": "D42", "FLOOD": "E42", "DROUGHT": "F42", "PESTS": "G42", "OTHERS": "H42"}
PREV_CELLS.update({f"P:{k}": c for k, c in PREV_COUNTS.items()})
DATES = {"DUE_DATE": "B57", "SUBMISSION_DATE": "C59"}              # sheet Information Accompanying
REMARKS = {"REASONS": "L21", "REMARKS": "L22"}                    # sheet Confidential, after remark lines (2), (3)
BIN_LIMITS = [(0, 1000), (1001, 5000), (5001, 10000), (10001, 15000), (15001, 20000), (20001, 25000), (25001, None)]


# ---------------------------------------------------------------- crops
is_cotton = selection.is_cotton


def cotton_codes(state: str, year: str, season: str) -> tuple[list[str], list[str]]:
    """(A-type codes, B-type codes) of the season: CROP_NM / CROPNAME with COTTON, A or B by its _A / _B part."""
    t = season_crops(state, year, season)
    a, b = [], []
    for r in t.to_dict("records"):
        if not is_cotton(r["CROP_NM"], r["CROPNAME"]):
            continue
        tag = (r["CROP_NM"] + " " + r["CROPNAME"]).upper()
        (b if re.search(r"(^|[_\s])B($|[_\s])", tag) else a).append(r["CROPCODE"])
    return sorted(a), sorted(b)


# ---------------------------------------------------------------- plots
@dataclass
class Plot:
    group: str                      # A | B
    uid: str
    sample: str
    cropcode: str
    district: str
    district_name: str
    os: str
    expt: str                       # I | II
    status: str = ""                # '' = weighed; m, l, r, nr
    x: float | None = None          # A: first 2 / 4 pickings (g); B: the weight
    y: float | None = None          # A: all pickings (g)
    flags: dict = field(default_factory=dict)   # HY, IRR, FERT, MANURE, PEST, COND, AFF (text)

    @property
    def weighed(self) -> bool:
        return self.status == "" and self.x is not None


def _weights(b5: pd.DataFrame, uid: str, picking: int) -> tuple[float | None, float | None]:
    """(first `picking` pickings, all pickings) in grams; None when the plot has no picking weight."""
    rows = b5[b5["UID"] == uid]
    if rows.empty:
        return None, None
    srl = pd.to_numeric(rows["SRL"], errors="coerce")
    w = pd.to_numeric(rows["WEIGHT"], errors="coerce")
    picks = w[srl.between(1, TOTAL_SRL - 1)]
    if picks.dropna().empty:
        return None, None
    total = w[srl == TOTAL_SRL].dropna()
    all_g = total.iloc[0] if len(total) else picks.sum()
    first = w[srl.between(1, picking)].dropna()
    return xround(first.sum() * 1000), xround(all_g * 1000)


def plots(state: str, year: str, season: str, a_codes, b_codes, picking: int) -> tuple[list[Plot], list[str]]:
    """Planned plots of both samples (Master List) with their status, weights and flags (BD-Cotton_A, BD-Cotton_B)."""
    samples = [s for s in SAMPLE_NAMES] + ["3", "4"]
    exp = data.experiments(state, year, season, samples, list(a_codes) + list(b_codes))
    data.require_validated(exp, "cotton")
    b5 = repo.load_table(state, year, BLOCK, stage="validated")
    b5 = b5[b5["UID"].isin(exp["UID"])] if not b5.empty else pd.DataFrame(columns=["UID", "SRL", "WEIGHT"])
    out, warn = [], {"not validated": 0, "no picking weight": 0}
    num = lambda s: pd.to_numeric(s, errors="coerce").fillna(9999)
    exp = exp.assign(_d=num(exp["DISTRICT"]), _s=num(exp["SELORDER"]), _e=num(exp["EXPT"]))
    for group, codes in (("A", a_codes), ("B", b_codes)):
        g = exp[exp["CROPCODE"].isin(codes)].sort_values(["SAMPLE", "_d", "_s", "_e", "CROPCODE"], kind="stable")
        for r in g.to_dict("records"):
            p = Plot(group, r["UID"], r["SAMPLE"], r["CROPCODE"], r["DISTRICT"], r["DISTRICTNAME"], r["SELORDER"],
                     {"1": "I", "2": "II"}.get(strip_zeros(r["EXPT"]), r["EXPT"]))
            if r["VALIDATED"] == "Yes" and r["INSPSTATE"] == "1":
                x, y = _weights(b5, r["UID"], picking)
                if r["REJ"] == "1":
                    p.status = REJECTED
                elif x is None:
                    p.status = NR
                    warn["no picking weight"] += 1
                else:
                    p.x, p.y = (x, y) if group == "A" else (y, None)
                p.flags = {"HY": r["SEEDTYPE"], "IRR": r["IFAPPLIED"], "FERT": r["FERTAPPLIED"],
                           "MANURE": r["MANRAPPLIED"], "PEST": r["PESTAPPLIED"], "COND": r["CROPCOND"],
                           "AFF": r["AFF"]}
            elif r["INSPSTATE"] == "2":
                p.status = MISSED
            elif r["INSPSTATE"] == "3":
                p.status = LOST
            else:
                p.status = NR
                if r["INSPSTATE"] == "1":
                    warn["not validated"] += 1
            out.append(p)
    msgs = []
    if warn["not validated"]:
        msgs.append(f"{warn['not validated']} harvested schedule(s) are not validated (Module 6.1) — counted as not "
                    "received (nr)")
    if warn["no picking weight"]:
        msgs.append(f"{warn['no picking weight']} validated schedule(s) have no picking weight in {BLOCK} — nr")
    return out, msgs


# ---------------------------------------------------------------- the sheet's formulas
def _f(v) -> float | None:
    try:
        f = float(clean(v))
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def _div(a, b):
    return None if a is None or b in (None, 0) else a / b


def _r(v, places=0):
    return None if v is None else xround(v, places)


def calculations(pl: list[Plot], gr, cf) -> dict[str, float | None]:
    """Sheet Calculations (Cotton) C7..C87, keyed by cell. None where Excel shows an error."""
    A = [p for p in pl if p.group == "A" and p.weighed]
    B = [p for p in pl if p.group == "B" and p.weighed]
    x, y, xb = [p.x for p in A], [p.y for p in A], [p.x for p in B]
    na, nb = len(x), len(xb)
    C = {"C7": _f(gr), "C8": _f(cf), "C9": sum(x), "C10": sum(y), "C11": sum(xb), "C12": na, "C13": nb}
    C["C14"] = _r(_div(C["C9"], na))
    C["C16"] = _r(_div(C["C10"], na))
    C["C18"] = _r(_div(C["C16"], C["C14"]), 3)
    C["C20"] = _r(None if C["C18"] is None else C["C18"] ** 2, 2)
    C["C21"] = C["C9"] + C["C11"]
    C["C22"] = na + nb
    C["C23"] = _r(_div(C["C21"], C["C22"]))
    C["C25"], C["C26"] = C["C9"] ** 2, C["C10"] ** 2
    C["C27"] = sum(v * v for v in x)
    C["C28"] = sum(v * v for v in y)
    C["C29"] = sum(a * b for a, b in zip(x, y))
    sub = lambda a, b: None if b is None else a - b
    C["C30"] = sub(C["C27"], _r(_div(C["C25"], na)))
    C["C32"] = sub(C["C28"], _r(_div(C["C26"], na)))
    C["C34"] = sub(C["C29"], _r(_div(C["C9"] * C["C10"], na)))
    C["C37"] = _r(_div(C["C30"], na - 1))
    C["C39"] = _r(_div(C["C32"], na - 1))
    C["C41"] = _r(_div(C["C34"], na - 1))
    sxy = None if C["C30"] is None or C["C32"] is None or C["C30"] * C["C32"] <= 0 else math.sqrt(C["C30"] * C["C32"])
    C["C43"] = _r(_div(C["C34"], sxy), 2)
    C["C46"] = _r(None if C["C43"] is None else C["C43"] ** 2, 2)
    ok_t = C["C43"] is not None and na > 2 and C["C46"] < 1
    C["C47"] = _r(C["C43"] * xround(math.sqrt(na - 2), 5) / xround(math.sqrt(1 - C["C46"]), 5), 2) if ok_t else None
    C["C50"] = _r(C["C7"] * C["C8"], 5) if C["C7"] is not None and C["C8"] is not None else None
    C["C51"] = _r(C["C18"] * C["C23"], 2) if C["C18"] is not None and C["C23"] is not None else None
    C["C52"] = _r(C["C51"] * C["C50"]) if C["C51"] is not None and C["C50"] is not None else None
    R, R2, S2x, S2y, S2xy, N = C["C18"], C["C20"], C["C37"], C["C39"], C["C41"], C["C22"]
    ok = None not in (R, R2, S2x, S2y, S2xy) and na > 0 and N > 0
    C["C53"] = (xround((S2y - 2 * R * S2xy + R2 * S2x) / na) + xround((2 * R * S2xy - R2 * S2x) / N)) if ok else None
    C["C57"] = _r(C["C50"] ** 2 * C["C53"], 2) if C["C50"] is not None and C["C53"] is not None else None
    C["C59"] = _r(math.sqrt(C["C57"]), 2) if C["C57"] is not None and C["C57"] >= 0 else None
    C["C62"] = _r(_div(None if C["C59"] is None else C["C59"] * 100, C["C52"]), 2)
    ok = None not in (C["C16"], C["C41"], C["C23"], C["C14"]) and S2x
    C["C64"] = C["C16"] + xround(C["C41"] * (C["C23"] - C["C14"]) / S2x, 2) if ok else None
    C["C68"] = _r(C["C64"] * C["C50"]) if C["C64"] is not None and C["C50"] is not None else None
    C["C70"] = _r(_div(C["C41"], S2x), 2)
    C["C72"] = _r(None if C["C70"] is None else C["C70"] ** 2, 2)
    C["C73"] = (xround(1 / (na - 2) * (C["C32"] - C["C72"] * C["C30"]))
                if na > 2 and None not in (C["C32"], C["C72"], C["C30"]) else None)
    ok = None not in (C["C73"], S2y, C["C23"], C["C14"]) and na > 0 and N > 0 and C["C30"]
    C["C76"] = (xround(C["C73"] / na + (S2y - C["C73"]) / N) + xround(C["C73"] * (C["C23"] - C["C14"]) ** 2 / C["C30"])
                if ok else None)
    C["C79"] = _r(C["C50"] ** 2 * C["C76"]) if C["C50"] is not None and C["C76"] is not None else None
    C["C82"] = _r(math.sqrt(C["C79"]), 2) if C["C79"] is not None and C["C79"] >= 0 else None
    C["C85"] = _div(None if C["C82"] is None else C["C82"] * 100, C["C68"])      # not rounded in the sheet
    C["C87"] = _r(None if C["C82"] is None else C["C82"] ** 2)
    return C


def choose_method(C: dict) -> dict:
    """Sheet T-test D6, D8, D10: the method with the lower % S.E. (ratio first when equal)."""
    ratio, regr = C["C62"], C["C85"]
    cands = [(v, m) for v, m in ((ratio, "Ratio"), (regr, "Regression")) if v is not None]
    if not cands:
        return {"method": "", "yield": None, "variance": None, "pct_se": None, "se": None}
    pct, method = min(cands, key=lambda t: t[0])
    if method == "Ratio":
        return {"method": method, "yield": C["C52"], "variance": C["C57"], "pct_se": pct, "se": C["C59"]}
    return {"method": method, "yield": C["C68"], "variance": C["C79"], "pct_se": pct, "se": C["C82"]}


def _fixed(v) -> str:
    """Excel FIXED(v, 0): text, half away from zero."""
    return "" if v is None else f"{xround(v):,.0f}"


def current_counts(pl: list[Plot]) -> dict[str, int]:
    """Sheet info(p) current year (sums of sheet cal): receipt, yield classes, ancillary, condition, reasons.
    Ancillary flags of B plots are read from their own columns (the reference sheet reads B plots' I-M columns, two
    to the right — HY from F, Irr from M …; see README §8 E16)."""
    out = {"ANALYSED": sum(1 for p in pl if p.weighed), "MISSED": sum(p.status == MISSED for p in pl),
           "LOST": sum(p.status == LOST for p in pl), "REJECTED": sum(p.status == REJECTED for p in pl),
           "NR": sum(p.status == NR for p in pl)}
    out["PLANNED"] = out["ANALYSED"] + out["MISSED"] + out["LOST"] + out["REJECTED"] + out["NR"]
    for (code, _c, _l), (lo, hi) in zip(info.BINS, BIN_LIMITS):
        out[code] = sum(1 for p in pl if p.weighed and p.x >= lo and (hi is None or p.x <= hi))
    flag = lambda p, k, v="1": int(clean(p.flags.get(k, "")) == v)
    for k in ("HY", "IRR", "FERT", "MANURE", "PEST"):
        out[k] = sum(flag(p, k) for p in pl)
    for k, v in (("GOOD", "1"), ("NORMAL", "2"), ("BELOW_NORMAL", "3"), ("DAMAGED", "4")):
        out[k] = sum(flag(p, "COND", v) for p in pl)
    for k, v in (("HEAVY_RAIN", "1"), ("FLOOD", "2"), ("DROUGHT", "3"), ("PESTS", "4"), ("OTHERS", "9")):
        out[k] = sum(flag(p, "AFF", v) for p in pl)
    return out


def t_test(est: dict, v: dict) -> dict:
    """Sheet T-test: Current vs Previous (pre yield / variance) and Current vs CES (variance (CES·%SE/100)²)."""
    def one(y2, v2):
        y1, v1 = est["yield"], est["variance"]
        if None in (y1, v1, y2, v2) or v1 + v2 <= 0:
            return {"y2": y2, "v2": v2, "t": None, "sign": NA, "result": NA}
        t = abs(xround((y1 - y2) / math.sqrt(v1 + v2), 2))
        return {"y2": y2, "v2": v2, "t": t, "sign": ">" if t > T_LIMIT else "<",
                "result": "Significant" if t > T_LIMIT else "Insignificant"}
    cy, cs = _f(v.get("CES_YIELD")), _f(v.get("CES_SE"))
    return {"prev": one(_f(v.get("PRE_YIELD")), _f(v.get("PRE_VAR"))),
            "ces": one(cy, (cy * cs / 100) ** 2 if cy is not None and cs is not None else None)}


# ---------------------------------------------------------------- previous years (fetch / save)
def defaults(state: str, year: str, season: str, season_name: str, crop_cd: str, codes, ginning: str,
             prepared_by: str = "") -> dict[str, str]:
    """Prev_year_details as fetched: ratios from crop_info.csv, CES (store.latest_ces), the previous year's estimate
    and Information Accompanying counts and the 5-year table from the All_Crops.csv of those years."""
    info_ = lookups.load_crop_info()
    st = state_code(state, year)
    ratio = lambda col: next((x for x in (info_.value(lookups.crop_key(st, season, c), col) for c in codes) if x), "")
    cur_row = store.crop_row(store.all_crops(state, year, season_name), season, crop_cd, SAMPLE)
    v = {"PREPARED_BY": clean(prepared_by) or clean(cur_row.get("PREPARED_BY", "")),
         "CF": ratio("CONVERSION_FACTOR"), "GR": clean(ginning), "DR": ratio("DRIAGE_RATIO")}
    cy, cs, cyear = store.latest_ces(state, year, season, season_name, crop_cd, sample=SAMPLE)
    v.update({"CES_YIELD": cy, "CES_SE": cs, "CES_YEAR": cyear})
    prev = store.crop_row(store.all_crops(state, shift_label(year, -1), season_name), season, crop_cd, SAMPLE)
    v.update({"PRE_YIELD": clean(prev.get("YIELD", "")), "PRE_VAR": clean(prev.get("VARIANCE", ""))})
    v.update({f"P:{k}": clean(prev.get(info.IA_PREFIX + k, "")) for k in PREV_COUNTS})
    for i in range(1, 6):
        y = shift_label(year, -i)
        df = store.all_crops(state, y, season_name)
        r = store.crop_row(df, season, crop_cd, SAMPLE)
        ces = store.ces_of(df, season, crop_cd, SAMPLE)
        v.update({f"YE{i}": y, f"IY{i}": clean(r.get("YIELD", "")), f"IS{i}": clean(r.get("PCT_SE", "")),
                  f"CY{i}": ces[0], f"CS{i}": ces[1]})
    for k in DATES:
        v[k] = clean(cur_row.get(k, ""))
    for k, col in (("REASONS", "CONF_REASONS"), ("REMARKS", "CONF_REMARKS")):
        v[k] = clean(cur_row.get(col, ""))
    return v


def check_numbers(v: dict) -> list[str]:
    """Typed previous-year values that must be numbers (or blank / NA)."""
    keys = (["CF", "GR", "DR", "CES_YIELD", "CES_SE", "PRE_YIELD", "PRE_VAR"] + [f"P:{k}" for k in PREV_COUNTS]
            + [f"{p}{i}" for p in ("IY", "IS", "CY", "CS") for i in range(1, 6)])
    bad = [k for k in keys if clean(v.get(k, "")) and clean(v.get(k)).upper() not in info.NA_WORDS
           and _f(v.get(k)) is None]
    years = [v.get(f"YE{i}", "") for i in range(1, 6) if v.get(f"YE{i}") and not info.YEAR_RE.match(v[f"YE{i}"])]
    return [f"{k} must be a number" for k in bad] + [f"year '{y}' must look like 2024-25" for y in years]


# ---------------------------------------------------------------- the run
@dataclass
class CottonRun:
    state: str
    year: str
    season: str
    season_name: str
    picking: int
    a_codes: list[str]
    b_codes: list[str]
    plots: list[Plot]
    values: dict[str, str]                       # Prev_year_details + dates + remarks (entry boxes)
    fetched: dict[str, str]                      # the same as first read (to save only what changed)
    warnings: list[str] = field(default_factory=list)
    calc: dict = field(default_factory=dict)
    estimate: dict = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    tests: dict = field(default_factory=dict)
    workbook: object = None                      # openpyxl Workbook of the 7 sheets (screen + file)
    path: object = None

    @property
    def crop_cd(self) -> str:
        return (self.a_codes or self.b_codes)[0][:2]

    @property
    def crop_nm(self) -> str:
        return COTTON

    @property
    def state_code(self) -> str:
        return state_code(self.state, self.year)

    @property
    def previous_year(self) -> str:
        return shift_label(self.year, -1)

    @property
    def id(self) -> str:
        return store.make_id(self.state_code, self.year, self.season, SAMPLE_CODE, self.crop_cd)


def compute(run: CottonRun) -> CottonRun:
    v = run.values
    run.calc = calculations(run.plots, v.get("GR"), v.get("CF"))
    run.estimate = choose_method(run.calc)
    run.counts = current_counts(run.plots)
    run.tests = t_test(run.estimate, v)
    return run


def start(state: str, year: str, season: str, season_name: str, picking: int, ginning: str,
          prepared_by: str = "") -> CottonRun:
    """6.2 Submit for cotton: plots, previous-year details fetched, every sheet computed and saved."""
    if picking not in PICKINGS:
        raise ValueError("Select 2-picking or 4-picking")
    if (_f(ginning) or 0) <= 0:
        raise ValueError("Enter the Ginning Ratio (a number greater than 0)")
    a, b = cotton_codes(state, year, season)
    if not a or not b:
        raise ValueError(f"Season {season} has no cotton A-type and B-type crop codes in the Master List")
    pl, warn = plots(state, year, season, a, b, picking)
    v = defaults(state, year, season, season_name, a[0][:2], a + b, ginning, prepared_by)
    run = CottonRun(state, year, season, season_name, picking, a, b, pl, v, dict(v), warn)
    from krishi_soft.modules.m06_estimates import cotton_book
    return cotton_book.save(compute(run))


def apply(run: CottonRun, values: dict[str, str], save_previous: bool = False) -> CottonRun:
    """Entry boxes changed (Prev_year_details NEXT, dates, remarks): recompute and save; with save_previous the
    previous-year values go to the All_Crops.csv of their years."""
    values = {k: clean(x) for k, x in values.items()}
    errs = check_numbers({**run.values, **values})
    if errs:
        raise ValueError("Prev_year_details: " + "; ".join(errs))
    run.values = {**run.values, **values}
    if save_previous:
        _save_previous(run)
    from krishi_soft.modules.m06_estimates import cotton_book
    return cotton_book.save(compute(run))


def _base(run: CottonRun, year: str) -> dict:
    return {"ID": store.make_id(run.state_code, year, run.season, SAMPLE_CODE, run.crop_cd),
            "STATE_CODE": run.state_code, "STATE": run.state, "YEAR": year, "SEASON_CODE": run.season,
            "SEASON": run.season_name, "SAMPLE_CODE": SAMPLE_CODE, "SAMPLE": SAMPLE, "CROP_CD": run.crop_cd,
            "CROP_NM": run.crop_nm}


def _save_previous(run: CottonRun) -> None:
    """Prev_year_details -> the previous year's row (estimate, IA counts) and the rows of the 5 years (ICS, CES);
    only values that differ from what was fetched."""
    v, old = run.values, run.fetched
    changed = lambda *ks: any(clean(v.get(k, "")) != clean(old.get(k, "")) for k in ks)
    py = run.previous_year
    row = {}
    if changed("PRE_YIELD", "PRE_VAR"):
        y, var = v.get("PRE_YIELD", ""), v.get("PRE_VAR", "")
        se = xround(math.sqrt(_f(var)), 2) if _f(var) is not None and _f(var) >= 0 else ""
        pct = xround(se * 100 / _f(y), 2) if se != "" and _f(y) else ""
        row.update({"YIELD": y, "VARIANCE": var, "SE": se, "PCT_SE": pct})
    if changed(*[f"P:{k}" for k in PREV_COUNTS]):
        row.update({info.IA_PREFIX + k: v.get(f"P:{k}", "") for k in PREV_COUNTS})
    if row:
        store.update_crop_rows(run.state, py, run.season_name, [{**_base(run, py), **row, "SOURCE": "entered in 6.2"}])
    for i in range(1, 6):
        y = v.get(f"YE{i}", "")
        if not info.YEAR_RE.match(y):
            continue
        r = {}
        if changed(f"IY{i}", f"IS{i}", f"YE{i}"):
            r.update({"YIELD": v.get(f"IY{i}", ""), "PCT_SE": v.get(f"IS{i}", "")})
        if changed(f"CY{i}", f"CS{i}", f"YE{i}"):
            r.update({store.CES_YIELD: v.get(f"CY{i}", ""), store.CES_PCT_SE: v.get(f"CS{i}", "")})
        if r:
            store.update_crop_rows(run.state, y, run.season_name, [{**_base(run, y), **r}])
    if changed("CES_YIELD", "CES_SE", "CES_YEAR") and info.YEAR_RE.match(v.get("CES_YEAR", "")):
        y = v["CES_YEAR"]
        store.update_crop_rows(run.state, y, run.season_name, [{
            **_base(run, y), store.CES_YIELD: v.get("CES_YIELD", ""), store.CES_PCT_SE: v.get("CES_SE", "")}])
    run.fetched = dict(v)


def save_rows(run: CottonRun) -> None:
    """All_Est_Values.csv (SAMPLES 4 = Combined) and All_Crops.csv (SAMPLE_CODE 4, SAMPLE Combined)."""
    v, e, c, t = run.values, run.estimate, run.counts, run.tests
    store.save_estimate_row(run.state, run.year, run.season_name, {
        "STATE": run.state_code, "YEAR": run.year, "SEASON": run.season, "SEASONNAME": run.season_name,
        "STATENAME": run.state, "CROP_CD": run.crop_cd, "SAMPLES": SAMPLE_CODE,
        "CROPCODES": ",".join(run.a_codes + run.b_codes), "CROP_NM": run.crop_nm, "YIELD": e["yield"],
        "VARIANCE": e["variance"], "AREA": "", "PLANNED": c["PLANNED"], "ANALYSED": c["ANALYSED"], "SE": e["se"],
        "PCT_SE": e["pct_se"], "REJECTED": c["REJECTED"], "DRIAGE_RATIO": v.get("DR", ""), "RECOVERY_RATIO": "",
        "CONVERSION_FACTOR": v.get("CF", ""), "PREPARED_BY": v.get("PREPARED_BY", ""), "METHOD": e["method"],
        "PICKING": run.picking, "GINNING_RATIO": v.get("GR", ""),
        "COMPOSITE_FACTOR": run.calc.get("C50")})
    row = {**_base(run, run.year), "YIELD": e["yield"], "PCT_SE": e["pct_se"], "VARIANCE": e["variance"],
           "SE": e["se"], "PLANNED": c["PLANNED"], "ANALYSED": c["ANALYSED"], "FOLD": "",
           "T_PREV": t["prev"]["t"], "SIG_PREV": t["prev"]["result"], "T_CES": t["ces"]["t"],
           "SIG_CES": t["ces"]["result"], "PREPARED_BY": v.get("PREPARED_BY", ""),
           **{k: v.get(k, "") for k in DATES}, "CONF_REASONS": v.get("REASONS", ""),
           "CONF_REMARKS": v.get("REMARKS", ""), "METHOD": e["method"], "PICKING": run.picking,
           "GINNING_RATIO": v.get("GR", ""), "SOURCE": "6.2 cotton",
           **{info.IA_PREFIX + k: c[k] for k in PREV_COUNTS}}
    store.update_crop_rows(run.state, run.year, run.season_name, [row])
    st = run.state_code
    ratios = {k: v[key] for key, k in (("CF", "CONVERSION_FACTOR"), ("DR", "DRIAGE_RATIO")) if v.get(key)}
    if ratios:                                       # typed ratios kept for next time (as 6.2)
        t = season_crops(run.state, run.year, run.season)
        names = dict(zip(t["CROPCODE"], zip(t["CROPNAME"], t["CROP_NM"])))
        codes = run.a_codes + run.b_codes
        lookups.set_crop_values({lookups.crop_key(st, run.season, c): ratios for c in codes},
                                base={lookups.crop_key(st, run.season, c): {"CROPNAME": names.get(c, ("", ""))[0],
                                                                         "CROP_CD": c[:2],
                                                                         "CROP_NM": names.get(c, ("", ""))[1]}
                                      for c in codes})


def last_ginning(state: str, year: str, season_name: str, season: str) -> tuple[str, str]:
    """(ginning ratio, picking) of the latest cotton estimate of this or the previous year (6.2 pre-fills them)."""
    for y in (year, shift_label(year, -1)):
        rows = repo.load_cached(paths.all_est_values_file(state, y, season_name))
        if "GINNING_RATIO" not in rows.columns:
            continue
        rows = rows[(rows["SEASON"] == season) & (rows["SAMPLES"] == SAMPLE_CODE) & (rows["GINNING_RATIO"] != "")]
        if len(rows):
            r = rows.iloc[-1]
            return clean(r["GINNING_RATIO"]), clean(r.get("PICKING", ""))
    return "", ""
