"""Module 6 for cotton. Expected numbers come from test-data/04_estimate/Cotton-4-picking/
KH_4_Picking_Cotton_Estimate.xlsx (its BD data and the cached results of its sheets Cotton and info(p))."""
import shutil

import pandas as pd
import pytest
from openpyxl import load_workbook

from krishi_soft.core import paths, repo
from krishi_soft.core.uid import ml_uid
from krishi_soft.modules.m06_estimates import cotton, cotton_book, selection, store

from conftest import REPO_ROOT, ml_row, rc7_row

REF = REPO_ROOT / "test-data" / "04_estimate" / "Cotton-4-picking" / "KH_4_Picking_Cotton_Estimate.xlsx"
ST, YR = "Tamil Nadu", "2025-26"


def _reference():
    """The reference workbook's BD plots (as cotton.Plot) and cached results (read-only, values)."""
    wb = load_workbook(REF, read_only=True, data_only=True)
    pl = []
    for sheet, group, rows, cols in (("BD-Group-(A)", "A", (5, 34), "EF"), ("BD-(Group-B)", "B", (5, 84), "E")):
        ws = wb[sheet]
        for r in ws.iter_rows(min_row=rows[0], max_row=rows[1], max_col=15, values_only=True):
            w = r[4] if group == "A" else r[4]
            y = r[5] if group == "A" else None
            fl = r[8:15] if group == "A" else r[6:13]
            p = cotton.Plot(group, "", "", "", "", "", "", "")
            if isinstance(w, (int, float)):
                p.x, p.y = float(w), (float(y) if y is not None else None)
            else:
                p.status = str(w).strip()
            if fl[0] not in (None, ""):
                p.flags = dict(zip(("HY", "IRR", "FERT", "MANURE", "PEST", "COND", "AFF"), (str(v) for v in fl)))
            pl.append(p)
    cached = {f"C{r}": v for r, (v,) in enumerate(wb["Cotton"].iter_rows(min_row=1, max_row=87, min_col=3,
                                                                          max_col=3, values_only=True), start=1)}
    info_rows = {r: v for r, v in enumerate(wb["info(p)"].iter_rows(min_row=1, max_row=54, max_col=13,
                                                                    values_only=True), start=1)}
    wb.close()
    return pl, cached, info_rows


def test_cotton_formulas_match_reference_workbook():
    pl, cached, inf = _reference()
    C = cotton.calculations(pl, None, None)
    for k in ("C9", "C10", "C11", "C12", "C13", "C14", "C16", "C18", "C20", "C21", "C22", "C23", "C30", "C32", "C34",
              "C37", "C39", "C41", "C43", "C46", "C47", "C51", "C53", "C64", "C70", "C72", "C73", "C76"):
        assert C[k] == pytest.approx(cached[k]), k
    assert (C["C14"], C["C16"], C["C18"], C["C23"], C["C51"], C["C53"], C["C64"], C["C76"]) == (
        5711, 6352, 1.112, 5251, 5839.11, 92956, 5692.21, 92199)
    n = cotton.current_counts(pl)
    row = lambda r, cols: [inf[r][ord(c) - 65] for c in cols]
    assert [n["PLANNED"], n["ANALYSED"], n["MISSED"], n["LOST"], n["REJECTED"], n["NR"]] == row(18, "BCFHKM")
    assert [n[b] for b in ("B0_1000", "B1001_5000", "B5001_10000", "B10001_15000", "B15001_20000",
                           "B20001_25000", "B_ABOVE_25000")] == row(22, "BCDFHKM")
    assert [n[k] for k in ("GOOD", "NORMAL", "BELOW_NORMAL", "DAMAGED")] == row(43, "CEHL")
    assert [n[k] for k in ("HEAVY_RAIN", "FLOOD", "DROUGHT", "PESTS", "OTHERS")] == row(52, "BCEHL")
    # the reference reads B plots' ancillary flags two columns to the right (README §8 E16): HY differs
    assert n["HY"] != inf[34][3]


def test_composite_factor_and_lower_se_method():
    pl, _cached, _inf = _reference()
    C = cotton.calculations(pl, "0.33", "3")
    assert (C["C50"], C["C52"], C["C57"], C["C59"], C["C62"]) == (0.99, 5781, 91106.18, 301.84, 5.22)
    assert (C["C68"], C["C79"], C["C82"]) == (5635, 90364, 300.61)
    assert C["C85"] == pytest.approx(300.61 * 100 / 5635)
    e = cotton.choose_method(C)
    assert (e["method"], e["yield"], e["variance"], e["pct_se"], e["se"]) == ("Ratio", 5781, 91106.18, 5.22, 301.84)
    t = cotton.t_test(e, {"PRE_YIELD": "5500", "PRE_VAR": "80000", "CES_YIELD": "5600", "CES_SE": "3"})
    assert t["prev"]["t"] == round(abs(5781 - 5500) / (91106.18 + 80000) ** 0.5, 2)
    assert t["ces"]["v2"] == pytest.approx((5600 * 3 / 100) ** 2) and t["ces"]["result"] in ("Significant",
                                                                                             "Insignificant")


def test_cotton_tick_rules():
    codes = ["0311", "0312", "0511", "1211", "1212", "5511", "5512"]
    cot = {"1211", "1212", "5511", "5512"}
    tick, show = selection.cotton_ticks(set(), {"5512"}, cot, codes)                # one cotton code -> all
    assert tick == cot and show == ["1211", "1212", "5511", "5512"]
    assert selection.cotton_ticks(cot, cot - {"1211"}, cot, codes) == (set(), None)  # one unticked -> none, all back
    assert selection.cotton_ticks(set(), {"0311"}, cot, codes) == ({"0311"}, ["0311", "0312"])   # its CROP_CD only
    assert selection.cotton_ticks({"0311"}, set(), cot, codes) == (set(), None)
    assert selection.is_cotton("COTTON_A") and not selection.is_cotton("JOWAR")


# ---------------------------------------------------------------- whole flow on files
@pytest.fixture
def cotton_data(sandbox):
    """A (1211) and B (5511) cotton plots of both samples, a non-cotton crop; picking weights in Sch20Block5p2."""
    shutil.copy(REPO_ROOT / "resources" / "cotton_estimate_template.xlsx", paths.cotton_template_file())
    rows = []
    for sample in ("1", "2"):
        for crop, name in (("1211", "COTTON_UI_A"), ("5511", "COTTON_UI_B"), ("0311", "JOWAR_UI")):
            for dist, dname in (("05", "DHARMAPURI"), ("08", "SALEM")):
                for sel in ("01", "02"):
                    for expt in ("1", "2"):
                        rows.append(ml_row(SAMPLE=sample, CROPCODE=crop, CROPNAME=name, DISTRICT=dist,
                                           DISTRICTNAME=dname, SELORDER=sel, EXPT=expt))
    ml = pd.DataFrame(rows)
    ml["UID"] = [ml_uid(r) for r in ml.to_dict("records")]
    ml["EXPTID"] = ml["UID"]
    repo.save(ml, paths.masterlist_file(ST, YR))
    rc7 = pd.DataFrame([rc7_row(EXPTID=u, ST=r["SAMPLE"], QTYP="5000", STYPE="1", IRR="1", FERTC="0", MANUR="1",
                                PEST="0", CROPCON="2", AFFECT="0") for u, r in zip(ml["UID"], ml.to_dict("records"))])
    rc7["UID"] = ml["UID"].values
    cot = ml["CROPCODE"].isin(["1211", "5511"]).values
    first_a = ml.index[ml["CROPCODE"] == "1211"][0]
    rc7.loc[first_a, "STAGIN"] = "3"                                       # one lost A plot
    repo.save(rc7, repo.schedule_table_file(ST, YR, "Sch20RC7"))
    repo.save(rc7, repo.schedule_table_file(ST, YR, "Sch20RC7", stage="validated"))       # Module 6.1: all passed
    picks = []
    for k, (u, ok) in enumerate(zip(ml["UID"], cot)):
        if not ok or u == ml.at[first_a, "UID"]:
            continue
        w = [1.0 + (k % 5) * 0.1, 1.2, 0.8 + (k % 3) * 0.1, 0.5, 0.3]
        for s, x in enumerate(w, start=1):
            picks.append({"EXPTID": u, "SRL": str(s), "WEIGHT": f"{x:.3f}", "UID": u})
        picks.append({"EXPTID": u, "SRL": "99", "WEIGHT": f"{sum(w):.3f}", "UID": u})
    repo.save(pd.DataFrame(picks), repo.schedule_table_file(ST, YR, cotton.BLOCK, stage="validated"))
    return sandbox


def test_cotton_whole_module_flow(cotton_data):
    assert cotton.cotton_codes(ST, YR, "1") == (["1211"], ["5511"])
    assert all(not selection.is_cotton(nm) for cd, nm, _c in selection.crop_groups(ST, YR, "1")
               if cd in ("03",)) and any(selection.is_cotton(nm) for _cd, nm, _c in selection.crop_groups(ST, YR, "1"))
    with pytest.raises(ValueError, match="Ginning"):
        cotton.start(ST, YR, "1", "KHARIF", 4, "", "tester")
    run = cotton.start(ST, YR, "1", "KHARIF", 4, "0.33", "tester")
    assert run.path.name == "12_KHARIF_COTTON.xlsx" and run.estimate["yield"] is None    # no conversion factor yet
    assert run.counts["PLANNED"] == 32 and run.counts["LOST"] == 1 and run.counts["ANALYSED"] == 31
    a = [p for p in run.plots if p.group == "A" and p.weighed]
    assert len(a) == 15 and all(p.x < p.y for p in a)          # x = first 4 pickings (g), y = the Total row (g)
    assert all(3000 < p.y < 5000 for p in a)                   # kg in Sch20Block5p2 -> g
    values = {"CF": "3", "PRE_YIELD": "5000", "PRE_VAR": "90000", "P:ANALYSED": "14", "P:LOST": "2",
              "IY2": "4800", "IS2": "5.1", "CY2": "4900", "CS2": "2.5", "CES_YIELD": "4900", "CES_SE": "2.5",
              "CES_YEAR": "2023-24"}
    run = cotton.apply(run, values, save_previous=True)
    e = run.estimate
    assert e["method"] in ("Ratio", "Regression") and e["yield"] > 0 and run.tests["prev"]["t"] is not None
    wb = load_workbook(run.path)
    assert wb.sheetnames == cotton_book.SAVED_ORDER == ["Confidential", "T-test", "Information Accompanying",
                                                         "Calculations", "Prev_year_details", "BD-Cotton_B",
                                                         "BD-Cotton_A"]
    assert (wb["Confidential"].page_setup.orientation, wb["Confidential"].page_setup.scale) == ("landscape", 91)
    assert wb["Information Accompanying"].page_setup.scale == 90 and wb["Calculations"]["C50"].value == 0.99
    bd = wb["BD-Cotton_A"]
    assert bd["E4"].value == "Gross 4\n(picking)" and bd["A5"].value == "DHARMAPURI" and bd["E5"].value == "l"
    assert bd.print_area == "'BD-Cotton_A'!$A$1:$O$20"
    est = repo.load_cached(paths.all_est_values_file(ST, YR, "KHARIF"))
    r = est[est["SAMPLES"] == "4"].iloc[-1]
    assert (r["CROP_CD"], r["CROPCODES"], r["CROP_NM"], r["PICKING"], r["GINNING_RATIO"], r["METHOD"]) == (
        "12", "1211,5511", "COTTON", "4", "0.33", e["method"])
    row = store.crop_row(store.all_crops(ST, YR, "KHARIF"), "1", "12", "Combined")
    assert (row["SAMPLE_CODE"], row["ID"], row["IA_PLANNED"], row["IA_LOST"]) == ("4", "33_2025-26_1_4_12", "32", "1")
    prev = store.crop_row(store.all_crops(ST, "2024-25", "KHARIF"), "1", "12", "Combined")
    assert (prev["YIELD"], prev["VARIANCE"], prev["IA_ANALYSED"], prev["IA_LOST"]) == ("5000", "90000", "14", "2")
    old = store.crop_row(store.all_crops(ST, "2023-24", "KHARIF"), "1", "12", "Combined")
    assert (old["YIELD"], old["PCT_SE"], old[store.CES_YIELD], old[store.CES_PCT_SE]) == ("4800", "5.1", "4900", "2.5")
    again = cotton.defaults(ST, YR, "1", "KHARIF", "12", ["1211", "5511"], "0.33")              # fetched next time
    assert (again["PRE_YIELD"], again["P:ANALYSED"], again["IY2"], again["CY2"], again["CF"], again["CES_YEAR"]) == (
        "5000", "14", "4800", "4900", "3", "2023-24")
    forms = cotton_book.forms(run)
    assert list(forms) == cotton_book.TABS
    assert {"CF", "GR", "PRE_YIELD", "P:ANALYSED", "YE1"} <= {b.cell.key for b in forms["Prev_year_details"].boxes
                                                            if b.cell.edit}
    run2 = cotton.start(ST, YR, "1", "KHARIF", 2, "0.33", "tester")                    # 2-picking: first 2 pickings
    a2 = [p for p in run2.plots if p.group == "A" and p.weighed]
    assert all(p2.x < p4.x for p2, p4 in zip(a2, a)) and load_workbook(run2.path)["BD-Cotton_A"]["E4"].value == \
        "Gross 2\n(picking)"
