"""Check 5. Estimates (components/c05_estimates.py) against the estimates the office stored in the old ESTIMATE.accdb
(table `estimate final table`; the repo's copy holds Tamil Nadu 2024-25 / 2025-26 and other states).

For each stored estimate of the state: its areas, merge codes, CF / driage / recovery are taken from the stored district
rows; the plots come from the app (master list + RC-7 with corrections); every district column is compared.
Combined estimates: the parts are found as the set of crops (same season, crop code starting with the label's two
digits) whose plots match the stored count. Reads only (the .accdb is opened as a copy).

    python tools/check_estimates.py ["TAMIL NADU" "Tamil Nadu"] [path/to/ESTIMATE.accdb]
        (app state name, the state's name as written in the .accdb)
Last result (2026-11): Tamil Nadu 47 of 61 identical district by district; the others differ only in plot data
(schedules received since, weights the office changed inside the old estimate form).
"""
import itertools
import sys

import pandas as pd
import pyodbc

import _app

APP = _app.setup()
from src.components import c05_estimates as est  # noqa: E402
from src.utils import folders as F  # noqa: E402
from src.utils import schedules  # noqa: E402

STATE = sys.argv[1] if len(sys.argv) > 1 else "TAMIL NADU"
OLDNAME = sys.argv[2] if len(sys.argv) > 2 else "Tamil Nadu"
ACC = _app.copy_of(sys.argv[3] if len(sys.argv) > 3 else _app.REPO / "01_estimate_files" / "ASSOFTWARE" / "ESTIMATE.accdb")
con = pyodbc.connect("DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=" + str(ACC) + ";ReadOnly=1", readonly=True)
old = pd.read_sql(f"SELECT * FROM [estimate final table] WHERE STATENAME = '{OLDNAME}'", con)
con.close()


def num(s):
    s = s.map(lambda v: v.decode("utf-16-le") if isinstance(v, (bytes, bytearray)) else v)
    return pd.to_numeric(s, errors="coerce")


COLS = ["village", "netweight", "netweight2", "expt", "area", "col11", "nij2", "mi-1", "ni-mi", "i", "ai2/ni",
        "agreenyield", "dryyield", "avy*area", "col12", "check"]
same_all, n_est = 0, 0
for (year, season, crop, sample, ident), g in old.groupby(["Year", "SEASONNAME", "CROPNAME", "SAMPLENAME", "id"],
                                                          sort=False, dropna=False):
    mlf = APP / "00_database" / F.MASTER_LIST / STATE / year / "master_list.csv"
    if not mlf.exists():
        continue
    ml = pd.read_csv(mlf, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    rc7 = schedules.rc7(STATE, year)
    sc = ml.loc[ml["SEASONNAME"].str.upper() == str(season).upper(), "SEASONCODE"]
    if sc.empty:
        print(f"?? {year} {season} {crop} {sample}: season not in master list")
        continue
    sc = sc.iloc[0]
    gd = g.dropna(subset=["DISTRICT"])
    gd = gd[gd["DISTRICT"].astype(str).str.strip() != ""]
    inputs = est.Inputs(cf=num(gd["variance_cf"]).max(), driage=num(gd["variance_driage ratio"]).max(),
                        recovery=num(gd["variance_recovery ratio"]).max(),
                        areas={d: float(a) for d, a in zip(gd["DISTRICT"], num(gd["variance_area"]).fillna(0))},
                        merges={d: (m if isinstance(m, str) else "") for d, m in zip(gd["DISTRICT"], gd["mdistric code"])})
    old_n = int(num(gd["variance_CountOfEXPT"]).fillna(0).sum())
    if sample == "COMBINED":
        cands = sorted({(sc, s, cc) for s, cc in zip(ml.loc[ml["SEASONCODE"] == sc, "SAMPLE"],
                                                       ml.loc[ml["SEASONCODE"] == sc, "CROPCODE"])
                        if cc[:2] == str(crop)[:2]})
        sel = None
        for k in range(2, min(4, len(cands)) + 1):
            for parts in itertools.combinations(cands, k):
                s = est.Selection(tuple(parts))
                b = est.district_base(est.harvested(est.experiments(ml, rc7, s)))
                if int(b["EXPT"].sum()) == old_n and set(b["DISTRICT"]) == set(gd["DISTRICT"]):
                    sel = s
                    break
            if sel:
                break
        if sel is None:
            print(f"?? {year} {season} {crop} COMBINED: no set of parts gives {old_n} plots ({len(cands)} candidates)")
            continue
    else:
        cc = ml.loc[(ml["SEASONCODE"] == sc) & (ml["CROPNAME"] == crop), "CROPCODE"]
        if cc.empty:
            print(f"?? {year} {season} {crop}: crop not in master list")
            continue
        sel = est.Selection(((sc, "1" if sample == "CENTRAL" else "2", cc.iloc[0]),))
    res = est.calculate(est.district_base(est.harvested(est.experiments(ml, rc7, sel))), inputs)
    new = res.districts.set_index("DISTRICT")
    o = gd.set_index("DISTRICT")
    diffs = []
    missing = sorted(set(o.index) ^ set(new.index))
    for d in o.index.intersection(new.index):
        for col in COLS:
            a, b = num(pd.Series([o.at[d, col]])).iloc[0], float(new.at[d, col])
            a = 0.0 if pd.isna(a) else a
            if not abs(a - b) <= 1e-6 * max(1, abs(a)):
                diffs.append(f"{d} {col}: old {a:g} new {b:g}")
    area = num(gd["area"]).fillna(0).sum()
    old_y = round(num(gd["avy*area"]).fillna(0).sum() / area) if area else 0
    n_est += 1
    ok = not diffs and not missing
    same_all += ok
    print(f"{'OK ' if ok else 'XX '} {year} {season:<6} {str(crop):<14} {sample:<8} parts {sel.key:<22} plots {old_n:>3} "
          f"| yield old {old_y:>6} new {res.yield_kg_ha:>6.0f} | %SE {res.pct_se} | "
          + ("" if ok else f"{len(diffs)} diffs; districts only on one side {missing}; " + "; ".join(diffs[:4])))
print(f"\n{same_all} of {n_est} stored estimates identical district by district")
