"""Module 6 — Crop Estimates. Expected numbers come from test-data/04_estimate (ESTIMATE.accdb results and the
T-test / Confidential workbooks), so these tests pin the port to the original calculations."""
import pandas as pd
import pytest
from openpyxl import load_workbook

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.uid import ml_uid
from krishi_soft.modules.m06_estimates import (calc, confidential, done, excel, info, prepare, selection, store,
                                              ttest)

from conftest import ml_row, rc7_row

ST, YR = "Tamil Nadu", "2025-26"


def _harvest(rows):
    return pd.DataFrame([{"DISTRICT": d, "DISTRICTNAME": "", "SELORDER": s, "NETWEIGHT": str(w)} for d, s, w in rows])


def _sheet(rows, cf="0.4", dr="1", rr="1"):
    """Area sheet rows (DISTRICT, AREA, MERGE_CODE) with the same ratios on every district."""
    return pd.DataFrame([{"CROPCODE": "9800", "DISTRICT": d, "DISTRICTNAME": f"D{d}", "AREA": a, "EXPT": "",
                          "MERGE_CODE": m, "MERGE_NAME": "", "CONVERSION_FACTOR": "0" if m == "1" else cf,
                          "DRIAGE_RATIO": "0" if m == "1" else dr, "RECOVERY_RATIO": "0" if m == "1" else rr}
                         for d, a, m in rows])


# ---------------------------------------------------------------- 6.2 calculation = ESTIMATE.accdb
def test_estimate_matches_access_one_district():
    # Puducherry 2025-26, season 5, PADDY_III, Central: Access yield 2423, variance 53161, %SE 9.5
    h = _harvest([("02", "01", 11300), ("02", "01", 11800), ("02", "02", 9900), ("02", "02", 11800),
                  ("02", "03", 6150), ("02", "03", 7000), ("02", "04", 11100), ("02", "04", 10200),
                  ("02", "05", 9000), ("02", "05", 10300)])
    r = calc.compute(h, _sheet([("02", "5.108", "")], cf="0.4", dr="0.9220", rr="0.6667"))
    assert (r.yield_, r.variance_value, r.pct_se, r.analysed) == (2423, 53161, 9.5, 10)
    assert r.se["Sw2"] == "Not Applicable"                                # 2 expts in every village


def test_estimate_matches_access_two_districts():
    # Puducherry 2025-26, season 1, PADDY_I (0100), Central: Access yield 2691, variance 39189, %SE 6.5
    h = _harvest([("02", "01", 11600), ("02", "01", 8700), ("02", "02", 12800), ("02", "02", 12900),
                  ("02", "03", 16250), ("02", "03", 8200), ("04", "01", 8600), ("04", "01", 8690),
                  ("04", "02", 7950), ("04", "02", 3620)])
    r = calc.compute(h, _sheet([("02", "3.339", ""), ("04", "0.751", "")], cf="0.4", dr="0.9247", rr="0.6667"))
    assert (r.yield_, r.variance_value, r.pct_se) == (2691, 39189, 7.4)
    d = r.districts.set_index("DISTRICT")
    assert (d.at["02", "agreenyield"], d.at["04", "village"], d.at["04", "i"]) == (11742, 2, 2)


def test_merged_district_matches_access_reports():
    # Tamil Nadu 2025-26 RABI, 1600 COMBINED (final table of ESTIMATE.accdb, reports INTERMEDIATE TABLE and
    # variance): 06 THIRUVANNAMALAI has merge dist code 1, 07 VILLUPURAM has merge dist code 06.
    raw = [("05", 2, 64920, 1171105400, 4, 1169429200.0, 8, "3", ""),
           ("06", 1, 34210, 599366500, 2, 585162050.0, 4, "27", "1"),
           ("07", 2, 55315, 822403725, 4, 810939612.5, 8, "11", "06"),
           ("10", 2, 42980, 488491800, 4, 484477700.0, 8, "3", ""),
           ("15", 2, 54200, 735468200, 4, 735293600.0, 8, "2", ""),
           ("20", 2, 70940, 1326601800, 4, 1315577300.0, 8, "2", ""),
           ("22", 2, 48005, 640255825, 4, 638806812.5, 8, "6", ""),
           ("26", 2, 29675, 227494025, 4, 224141412.5, 8, "3", ""),
           ("27", 2, 26860, 235042600, 4, 232493300.0, 8, "2", ""),
           ("33", 2, 67150, 1138975900, 4, 1132054850.0, 8, "6", "")]
    stats = pd.DataFrame([{"DISTRICT": d, "DISTRICTNAME": f"D{d}", "village": v, "netweight": y, "netweight2": y2,
                           "expt": n, "col11": c11, "nij2": nij2} for d, v, y, y2, n, c11, nij2, _a, _m in raw])
    sheet = _sheet([(d, a, m) for d, *_x, a, m in raw], cf="0.4", dr="0.7502", rr="1")
    assert calc.check_sheet(sheet) == []
    r = calc.reports(calc.final_table(stats, sheet))
    d = r.districts.set_index("DISTRICT")
    assert (d.at["07", "expt"], d.at["07", "village"], d.at["07", "area"], d.at["07", "agreenyield"],
            d.at["07", "dryyield"], d.at["07", "avy*area"], d.at["07", "ai2/ni"]) == (6, 3, 38, 14921, 4477, 170126, 241)
    assert (d.at["06", "expt"], d.at["06", "area"], d.at["06", "ccf"]) == (0, 0, 0)
    assert (r.intermediate["Σ area"], r.intermediate["Σ avy*area"], r.yield_) == (65, 275726, 4242)
    v = r.variance
    assert [v[f"col.{k}"] for k in range(4, 13)] == [38, 76, 10, 19, 18, 65, 268, 0, 0]
    assert (v["col.13"], v["col.14"], r.se["Sw2"]) == (7328375837.5, 6947707141, "Not Applicable")


def test_village_rule_and_area_sheet_checks():
    # Access counts a village (O/S '01'..'30') only with 1 or 2 experiments; O/S is taken within the district
    h = _harvest([("01", "01", 1000), ("01", "01", 1200), ("01", "01", 1100), ("01", "02", 900), ("01", "31", 800)])
    s = calc.district_stats(h).set_index("DISTRICT")
    assert (s.at["01", "village"], s.at["01", "expt"], s.at["01", "nij2"]) == (1, 5, 11)
    sheet = _sheet([("01", "10", "02"), ("02", "5", ""), ("03", "", "1")])
    errs = " | ".join(calc.check_sheet(sheet))
    assert "enter merge dist code 1 on district 02" in errs and "no district has 03" in errs
    assert "District 03 D03: enter a number for area" in errs             # its area is added to the target
    assert calc.check_sheet(_sheet([("01", "10", "02"), ("02", "5", "1")])) == []
    assert "not another district" in calc.check_sheet(_sheet([("01", "10", "09")]))[0]


# ---------------------------------------------------------------- 6.4 formulas = T-test workbooks
def test_ttest_double_fold_and_pooled_match_workbook():
    rows = lambda y1, v1, y2, v2: pd.DataFrame([
        {"CROPCODES": "1511", "YIELD": y1, "VARIANCE": v1, "AREA": "139", "PLANNED": "32", "ANALYSED": "30"},
        {"CROPCODES": "1512", "YIELD": y2, "VARIANCE": v2, "AREA": "39", "PLANNED": "8", "ANALYSED": "8"}])
    parts, fold, problem = ttest.choose_parts(rows("2124", "24648", "3044", "330136"), ["1511", "1512"])
    s = ttest.combine(parts, "State", fold)                           # 02 State.xlsx, comb('S)
    assert (fold, s.yield_, s.variance, s.se, s.pct_se) == ("double", 2326, 30879, 175.72, 7.55)
    assert ttest.t_value(s.yield_, s.variance, 2118, 33872) == 0.82
    assert ttest.t_value(s.yield_, s.variance, 2113, (2113 * 2.55 / 100) ** 2) == 1.16
    c = ttest.combine(rows("2337", "18143", "3257", "72364"), "Central", "double")     # 01 Central.xlsx
    assert (c.yield_, c.variance) == (2539, 14538)
    p = ttest.pooled(c, s)                                            # pool(p)
    assert (p.yield_, p.variance, p.se, p.pct_se, p.planned) == (2471, 9884, 99.42, 4.02, 80)
    assert ttest.t_value(p.yield_, p.variance, 2440, 11322) == 0.21
    assert ttest.t_value(c.yield_, c.variance, s.yield_, s.variance) == 1.0
    assert ttest.significance(3.17) == "Significant" and ttest.significance(None) == "N.A."
    single, fold, _ = ttest.choose_parts(rows("3545", "19736", "0", "0").head(1).assign(CROPCODES="9100"), ["9100"])
    e = ttest.combine(single, "State", fold)                          # single-fold 2 State.xlsx
    assert (fold, e.yield_, e.variance, e.se, e.pct_se) == ("single", 3545, 19736, 140.48, 3.96)
    assert ttest.choose_parts(rows("1", "1", "1", "1").head(1), ["1511", "1512"])[2].startswith("no 6.2 estimate")


def _sheet_texts(form):
    return {(b.row, b.col): b.cell.text for b in form.boxes}


def test_ttest_sheets_match_workbooks(tmp_path):
    """T-test Central / State / Pooled laid out and calculated as comb('c), comb('S), pool(p) of the double-fold
    (01 Central.xlsx, 02 State.xlsx) and single-fold (1 Central.xlsx) workbooks."""
    part = lambda code, y, v, a, n: {"CROPCODES": code, "YIELD": y, "VARIANCE": v, "AREA": a, "PLANNED": n,
                                     "ANALYSED": n, "PREPARED_BY": "tester"}
    est = {"Central": ttest.combine(pd.DataFrame([part("1511", "2337", "18143", "139", "20"),
                                                  part("1512", "3257", "72364", "39", "20")]), "Central", "double"),
           "State": ttest.combine(pd.DataFrame([part("1511", "2124", "24648", "139", "20"),
                                                part("1512", "3044", "330136", "39", "20")]), "State", "double")}
    prev = {"Central": (2601, 17007), "State": (2118, 33872), "Pooled": (2440, 11322)}
    ces_v = (2113 * 2.55 / 100) ** 2
    ttest.add_tests(est, prev, 2113, ces_v)
    res = ttest.TTestResult(ST, "2024-25", "1", "KHARIF", "15", "GROUNDNUT", ["1511", "1512"], est, {})
    res.workbook_extra = ttest.sheet_inputs({"1511": "UNIRRIGATED", "1512": "IRRIGATED"}, prev, 2113, 2.55,
                                            "2023-24", ces_v, {"state": ST, "year": "2024-25", "crop": "GROUNDNUT",
                                                               "season": "KHARIF", "prepared_by": "tester"})
    c = _sheet_texts(ttest.sheet_form(res, "Central"))                   # comb('c), rows / columns of the sheet
    assert (c[(6, 0)], c[(8, 0)], c[(8, 3)]) == ("Combined Sample (Central)", "UNIRRIGATED", "IRRIGATED")
    assert (c[(10, 2)], c[(10, 5)], c[(14, 2)], c[(17, 2)], c[(17, 7)], c[(21, 2)]) == (
        "2337", "3257", "139", "2113", "40", "2601")
    assert (c[(24, 5)], c[(29, 5)], c[(32, 5)], c[(34, 5)]) == ("2539", "14538", "120.57", "4.75")
    assert (c[(38, 9)], c[(38, 12)], c[(41, 9)], c[(41, 10)], c[(41, 12)], c[(42, 6)]) == (
        "0.35", "Insignificant", "3.23", ">", "Significant", "2903")
    s = _sheet_texts(ttest.sheet_form(res, "State"))                     # comb('S)
    assert (s[(24, 5)], s[(29, 5)], s[(32, 5)], s[(34, 5)], s[(21, 7)], s[(22, 7)], s[(38, 9)], s[(41, 9)]) == (
        "2326", "30879", "175.72", "7.55", "2440", "11322", "0.82", "1.16")
    p = _sheet_texts(ttest.sheet_form(res, "Pooled"))                    # pool(p)
    assert (p[(10, 2)], p[(10, 5)], p[(15, 5)], p[(19, 5)], p[(22, 5)], p[(24, 5)]) == (
        "2539", "2326", "2471", "9884", "99.42", "4.02")
    assert (p[(28, 9)], p[(31, 9)], p[(31, 12)], p[(34, 9)]) == ("0.21", "3.17", "Significant", "1")

    one = {"Central": ttest.combine(pd.DataFrame([part("0100", "3529", "18473", "158", "60")]), "Central",
                                    "single")}                           # single-fold 1 Central.xlsx
    ttest.add_tests(one, {"Central": (3734, 20927)}, 3617, (3617 * 1.51 / 100) ** 2)
    res1 = ttest.TTestResult(ST, YR, "1", "KHARIF", "01", "PADDY", ["0100"], one, {})
    res1.workbook_extra = ttest.sheet_inputs({}, {"Central": (3734, 20927)}, 3617, 1.51, "2023-24",
                                             (3617 * 1.51 / 100) ** 2, res.workbook_extra["header"])
    form = ttest.sheet_form(res1, "Central")
    f = _sheet_texts(form)
    assert (f[(10, 0)], f[(10, 2)], f[(12, 0)], f[(38, 9)], f[(41, 9)], f[(42, 6)]) == (
        "Yield central", "3529", "Variance central", "1.03", "0.6", "2983")
    assert 0 in form.hidden_rows and 24 in form.hidden_rows and 38 not in form.hidden_rows
    book = excel.write_sheets(tmp_path / "t.xlsx", {"T-test Central": [("form", form)]})
    ws = load_workbook(book)["T-test Central"]
    assert ws.row_dimensions[1].hidden and not ws.row_dimensions[39].hidden and ws["J39"].value == 1.03
    assert ws.page_setup.fitToHeight == 1


# ---------------------------------------------------------------- whole flow 6.2 -> 6.5 on files
@pytest.fixture
def jowar(sandbox):
    """Jowar UI (0311) and IR (0312), Central and State, two districts; every planned schedule validated."""
    rows, weights = [], iter(range(1000, 9000, 137))
    for sample in ("1", "2"):
        for crop, name in (("0311", "JOWAR_UI"), ("0312", "JOWAR_IR")):
            for dist, dname in (("01", "THIRUVALLUR"), ("02", "CHENNAI")):
                for sel in ("01", "02"):
                    for expt in ("1", "2"):
                        rows.append(ml_row(SAMPLE=sample, CROPCODE=crop, CROPNAME=name, DISTRICT=dist,
                                           DISTRICTNAME=dname, SELORDER=sel, EXPT=expt))
    ml = pd.DataFrame(rows)
    ml["UID"] = [ml_uid(r) for r in ml.to_dict("records")]
    ml["EXPTID"] = ml["UID"]
    repo.save(ml, paths.masterlist_file(ST, YR))
    rc7 = pd.DataFrame([rc7_row(EXPTID=u, ST=r["SAMPLE"], QTYP=str(next(weights)), STYPE="1", IRR="1")
                        for u, r in zip(ml["UID"], ml.to_dict("records"))])
    rc7["UID"] = ml["UID"].values
    rc7.loc[0, "STAGIN"] = "2"                                            # one missed schedule
    repo.save(rc7, repo.schedule_table_file(ST, YR, "Sch20RC7"))
    repo.save(rc7, repo.schedule_table_file(ST, YR, "Sch20RC7", stage="validated"))    # Module 6.1: all passed
    return sandbox


def _run_71(sample, crops, area="100"):
    sel = selection.make_selection("1", "KHARIF", [sample], crops)
    prep = prepare.prepare(ST, YR, sel)
    sheet = prep.area_sheet.assign(AREA=area)
    ratios = {"DRIAGE_RATIO": "1", "RECOVERY_RATIO": "1", "CONVERSION_FACTOR": "0.4"}
    return prep, prepare.calculate(ST, YR, prep, sheet, ratios, "tester")


def test_prepared_crop_locked_until_validated_data_change(jowar):
    """F47: 6.2 locks a crop code estimated for these samples until its validated rows change."""
    assert done.prepared_codes(ST, YR, "1", "KHARIF", ["1"], ["0311", "0312"]) == set()
    _run_71("1", ["0311"])
    assert done.prepared_codes(ST, YR, "1", "KHARIF", ["1"], ["0311", "0312"]) == {"0311"}
    assert done.prepared_codes(ST, YR, "1", "KHARIF", ["2"], ["0311"]) == set()          # other sample
    assert done.prepared_codes(ST, YR, "1", "KHARIF", ["1", "2"], ["0311"]) == set()
    vfile = repo.schedule_table_file(ST, YR, "Sch20RC7", stage="validated")
    val = repo.load_cached(vfile)
    val.loc[1, "QTYP"] = "4321"                                                          # a validated value changes
    repo.save(val, vfile)
    assert done.prepared_codes(ST, YR, "1", "KHARIF", ["1"], ["0311"]) == set()
    _run_71("1", ["0311"])
    assert done.prepared_codes(ST, YR, "1", "KHARIF", ["1"], ["0311"]) == {"0311"}
    book = paths.crop_workbook_file(ST, YR, "KHARIF", "03", "JOWAR")
    book.unlink()                                                                         # output removed
    assert done.prepared_codes(ST, YR, "1", "KHARIF", ["1"], ["0311"]) == set()


def test_estimate_needs_every_schedule_validated(jowar):
    rc7 = repo.load_rc7(ST, YR)
    repo.save(rc7.drop(index=[0, 3]), repo.schedule_table_file(ST, YR, "Sch20RC7", stage="validated"))
    repo._cache.clear()
    sel = selection.make_selection("1", "KHARIF", ["1"], ["0311"])
    with pytest.raises(ValueError, match="Validate all schedules") as err:
        prepare.prepare(ST, YR, sel)
    assert "2 received schedule(s) of 0311 are not validated" in str(err.value)
    with pytest.raises(ValueError, match="Validate all schedules"):
        info.load(ST, YR, "1", "KHARIF", "03", ["1"])
    prepare.prepare(ST, YR, selection.make_selection("1", "KHARIF", ["1"], ["0312"]))     # 0312: all validated


def test_red_rows_rejected_and_few_experiments():
    assert prepare.rejected({"REJ": "1"}) and not prepare.rejected({"REJ": "0"}) and not prepare.rejected({})
    assert prepare.few_experiments({"EXPT": "3"}) and not prepare.few_experiments({"EXPT": "4"})


def test_prepare_estimate_flow(jowar):
    sel = selection.make_selection("1", "KHARIF", ["1"], ["0311", "1400"])
    with pytest.raises(ValueError, match="same 2-digit crop code"):
        prepare.prepare(ST, YR, sel)
    prep, out = _run_71("1", ["0311"])
    assert prep.counts["PLANNED"] == 8 and prep.counts["MISSED"] == 1 and out.result.analysed == 7
    assert list(prep.area_sheet["DISTRICT"]) == ["01", "02"] and prep.missing == [
        "Driage ratio", "Recovery ratio", "Conversion factor", "area of 2 district(s)"]
    row = store.load_estimate_rows(ST, YR, "KHARIF").iloc[0]
    assert (row.SAMPLES, row.CROPCODES, row.CROP_CD, row.YIELD, row.ANALYSED) == ("1", "0311", "03",
                                                                                  str(out.result.yield_), "7")
    path = paths.crop_workbook_file(ST, YR, "KHARIF", "03", "JOWAR")
    assert path.name == "03_KHARIF_JOWAR.xlsx"
    wb = load_workbook(path)
    pages = ["Compiled", "Intermediate", "%SE", "Variance", "Area", "BD"]
    assert wb.sheetnames == [f"{p} (C_0311)" for p in pages]
    for ws in wb.worksheets:                                                    # the sample as selected
        vals = [c.value for row in ws.iter_rows() for c in row if c.value]
        assert "sample: Central" in vals or ("sample" in vals and "Central" in vals), ws.title
    compiled = [c.value for row in wb["Compiled (C_0311)"].iter_rows() for c in row if c.value]
    assert "33_2025-26_1_1_03" in compiled                                       # Estimate ID as 6.3
    _run_71("1", ["0311"], area="120")                                          # area kept per CROPCODE + DISTRICT
    _run_71("1", ["0312"])
    _run_71("2", ["0311", "0312"])
    names = load_workbook(path).sheetnames
    assert names[:7] == [f"{p} (C_0311)" for p in pages] + ["Compiled (C_0312)"]
    assert names[-1] == "BD (S_0300)" and len(names) == 18
    path_a = paths.district_area_file(ST, YR, "KHARIF")
    assert path_a.name == "CropWise_District_Area.csv"
    raw = open(path_a, encoding="utf-8-sig").read().splitlines()
    assert raw[0] == "CROPCODE,DISTRICT,DISTRICTNAME,AREA,UPDATED_ON"
    assert raw[1].startswith('"=""0300""","=""01""",') and raw[3].startswith('"=""0311""","=""01""",THIRUVALLUR,120,')
    assert len(raw) == 7                                                        # 0300, 0311, 0312 x 2 districts
    wb = load_workbook(path)
    for ws in wb.worksheets:                                              # printing: A4 landscape, all columns
        assert (ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToWidth,
                ws.page_setup.fitToHeight, ws.sheet_properties.pageSetUpPr.fitToPage) == ("landscape", 9, 1, 0, True)
    area = wb["Area (C_0311)"]
    heads = [c.value for row in area.iter_rows() for c in row if c.value]
    assert "conversion factor: 0.4" in heads and "driage ratio: 1" in heads   # once, in the header fields
    assert not {"conversion factor", "driage ratio", "recovery ratio"} & set(heads)    # no column per district
    codes = [c for c in area["B"] if c.value in ("01", "02")]             # DISTRICT code column: text, left
    assert [(c.value, c.data_type, c.alignment.horizontal) for c in codes] == [("01", "s", "left"),
                                                                              ("02", "s", "left")]
    info_ = lookups.load_crop_info()
    assert info_.value(lookups.crop_key("33", "1", "0311"), "CONVERSION_FACTOR") == "0.4"
    assert info_.value(lookups.crop_key("33", "1", "0311"), "CROP_NM") == "JOWAR"           # owner's row kept
    prep2 = prepare.prepare(ST, YR, sel.__class__("1", "KHARIF", ("1",), ("0311",)))
    assert prep2.ratios["CONVERSION_FACTOR"] == "0.4" and set(prep2.area_sheet["AREA"]) == {"120"}   # reused
    sel_cs = selection.make_selection("1", "KHARIF", ["1", "2"], ["0311"])                 # Comb run of 0311
    prep3 = prepare.prepare(ST, YR, sel_cs)
    assert set(prep3.area_sheet["AREA"]) == {"120"}
    assert prepare.sheet_name("Area Sheet", sel_cs) == "Area (Comb_0311)"
    # a CropWise_District_Area.csv edited in Excel (codes without leading zeros) is still read on CROPCODE + DISTRICT
    path_a = paths.district_area_file(ST, YR, "KHARIF")
    raw = open(path_a, encoding="utf-8-sig").read().replace('"=""0311""","=""01""",THIRUVALLUR,120,',
                                                            '311,1,THIRUVALLUR,77,')
    path_a.write_text(raw, encoding="utf-8-sig")
    repo._cache.clear()
    prep4 = prepare.prepare(ST, YR, sel.__class__("1", "KHARIF", ("2",), ("0311",)))
    assert list(prep4.area_sheet["AREA"]) == ["77", "120"]


def test_information_ttest_confidential_flow(jowar):
    for sample in ("1", "2"):
        for crop in ("0311", "0312"):
            _run_71(sample, [crop])
    prev_year = "2024-25"
    # earlier years: a 6.4 estimate and CES in their All_Crops.csv
    store.update_crop_rows(ST, "2023-24", "KHARIF", [
        {"SEASON_CODE": "1", "CROP_CD": "03", "SAMPLE": "Pooled", "YIELD": "1000", "PCT_SE": "5.2",
         store.CES_YIELD: "987", store.CES_PCT_SE: "2.93"}])
    ia = info.load(ST, YR, "1", "KHARIF", "03", ["1", "2"])
    assert ia.crop_nm == "JOWAR" and ia.crops == ["0311", "0312"] and not ia.previous_found
    assert (ia.current["PLANNED"], ia.current["ANALYSED"], ia.current["MISSED"], ia.current["IRR"]) == (32, 31, 1, 31)
    assert [r["YEAR"] for r in ia.five] == ["2024-25", "2023-24", "2022-23", "2021-22", "2020-21"]
    assert (ia.five[1]["ICS"], ia.five[1]["CES"]) == ("1000(5.20)", "987(2.93)")
    v = info.entry_values(ia)                                             # the form's entry boxes
    assert (v["H:YEAR"], v["H:STATE"], v["H:CROP"], v["H:SAMPLE"], v["PREPARED_BY"]) == (
        YR, "TAMIL NADU", "JOWAR", "POOLED", "tester")
    for k in info.PREV_EDIT:
        v[f"P:{k}"] = str(ia.current[k])
    v.update({"IY1": "650(6.15)", "CY1": "1521(3.91)", "CY2": "na", "IY5": "NA", "DUE_DATE": "15-01-2026",
              "SUBMISSION_DATE": "10-01-2026"})
    form = info.layout(ia, v)
    assert any(b.cell.text == "NSO (FOD), AGRICULTURAL STATISTICS WING" for b in form.boxes)
    calc_ = info.computed(form)
    assert calc_["c:P:PLANNED"] == "32" and calc_["c:ID"] == "33_2025-26_1_3_03" == ia.id
    assert info.computed(info.layout(ia, {**v, "H:SAMPLE": "CENTRAL"}))["c:ID"] == "33_2025-26_1_1_03"
    with pytest.raises(ValueError, match="must look like 1000"):
        info.save(ia, {**v, "CY2": "abc"})
    wb_path = info.save(ia, v)
    assert wb_path.name == "03_KHARIF_JOWAR.xlsx"
    ws = load_workbook(wb_path)[info.IA_SHEET]
    assert (ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToWidth,
            ws.page_setup.fitToHeight) == ("landscape", 9, 1, 1)                  # Fit Sheet on One Page
    assert ws["A1"].value is None and any(c.value == info.ID_LABEL for row in ws.iter_rows() for c in row)
    cur = store.all_crops(ST, YR, "KHARIF")
    row = store.crop_row(cur, "1", "03", "Pooled")
    assert (row["ID"], row["IA_ANALYSED"], row["DUE_DATE"], row["SUBMISSION_DATE"]) == (
        "33_2025-26_1_3_03", "31", "15-01-2026", "10-01-2026")
    prev_csv = store.all_crops(ST, prev_year, "KHARIF")
    p = store.crop_row(prev_csv, "1", "03", "Pooled")
    assert (p["IA_ANALYSED"], p["IA_PLANNED"], p["YIELD"], p["PCT_SE"], p[store.CES_YIELD], p[store.CES_PCT_SE]) == (
        "31", "32", "650", "6.15", "1521", "3.91")
    old = store.crop_row(store.all_crops(ST, "2023-24", "KHARIF"), "1", "03", "Pooled")
    assert (old[store.CES_YIELD], old["YIELD"]) == ("NA", "1000")                     # data not available
    assert not ia.saved
    again = info.load(ST, YR, "1", "KHARIF", "03", ["1", "2"])                      # read back
    assert again.saved                                                            # T-test enabled straight away
    assert (again.five[1]["CES"], again.five[4]["ICS"]) == ("NA", "NA")
    assert again.previous_found and again.five[0]["CES"] == "1521(3.91)" and again.fields["DUE_DATE"] == "15-01-2026"

    assert not confidential.ready(ST, YR, "1", "KHARIF", "03")
    res = ttest.run(ST, YR, "1", "KHARIF", "03")
    assert {k: e.fold for k, e in res.estimates.items()} == {"Central": "double", "State": "double",
                                                             "Pooled": "pooled"}
    assert res.estimates["Pooled"].planned == 32 and len(res.estimates["Pooled"].tests) == 3
    assert res.inputs["CES yield"] == "1521" and res.inputs["CES reference year"] == prev_year
    cur = store.all_crops(ST, YR, "KHARIF")
    assert list(cur["SAMPLE"]) == ["Central", "State", "Pooled"]                     # one row per estimate
    assert store.crop_row(cur, "1", "03", "Pooled")["IA_ANALYSED"] == "31"           # 6.3 columns kept
    assert list(cur["ID"]) == ["33_2025-26_1_1_03", "33_2025-26_1_2_03", "33_2025-26_1_3_03"]

    assert confidential.ready(ST, YR, "1", "KHARIF", "03")
    conf = confidential.generate(ST, YR, "1", "KHARIF", "03")
    pool = conf.rows["Pooled"]
    assert (pool["planned"], pool["prev"], pool["prev_se"], pool["ces"], pool["ces_se"], conf.ces_year) == (
        32, 650, 6.15, 1521, 3.91, prev_year)
    confidential.save(conf, {"REASONS": "late rains", "REMARKS": "normal season"})
    assert confidential.compute(ST, YR, "1", "KHARIF", "03").remarks == {"REASONS": "late rains", "REMARKS": "normal season"}
    book = load_workbook(conf.workbook)
    assert book.sheetnames[:5] == info.SHEET_ORDER and book.sheetnames[5] == "Compiled (C_0311)"
    ws = book[confidential.SHEET]
    assert confidential.SHEET == "Confidential" and ws["V27"].value == "निदेशक / उप निदेशक"
    assert (ws["B14"].font.name, ws["B14"].font.sz, ws["D14"].font.b, ws["D14"].alignment.vertical) == (
        "Mangal", 16, True, "top")
    assert (ws.page_setup.scale, ws.page_setup.orientation, ws.page_setup.paperSize, ws.print_area,
            ws.sheet_view.view, ws.sheet_view.zoomScale, ws.page_margins.left, ws.print_options.verticalCentered) == (
        90, "landscape", 9, "'Confidential'!$B$3:$W$29", "pageBreakPreview", 85, 0, True)
    assert ws["B6"].border.bottom.style == "medium" and ws["D8"].border.bottom.style == "thin"
    assert ws.column_dimensions["A"].width == 9.11 and ws.row_dimensions[7].height == 3.6
    vals = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
    assert "late rains" in vals and "एकीकृत" in vals

    # F47: each step's crop is locked until its own inputs change
    assert done.ia_done(ST, YR, "1", "KHARIF", ["1", "2"], ["03"]) == {"03"}
    assert done.ia_done(ST, YR, "1", "KHARIF", ["1"], ["03"]) == set()           # IA saved for Central + State only
    assert done.ttest_done(ST, YR, "1", "KHARIF", ["03"]) == {"03"}
    assert done.confidential_done(ST, YR, "1", "KHARIF", ["03"]) == {"03"}
    _run_71("1", ["0311"], area="250")                                           # the 6.2 output of crop 03 changes
    assert done.ia_done(ST, YR, "1", "KHARIF", ["1", "2"], ["03"]) == set()
    assert done.ttest_done(ST, YR, "1", "KHARIF", ["03"]) == set()
    assert done.confidential_done(ST, YR, "1", "KHARIF", ["03"]) == {"03"}       # 6.4 output not changed yet
    ttest.run(ST, YR, "1", "KHARIF", "03")                                       # new T-test values
    assert done.ttest_done(ST, YR, "1", "KHARIF", ["03"]) == {"03"}
    assert done.confidential_done(ST, YR, "1", "KHARIF", ["03"]) == set()


def test_confidential_matches_workbook():
    """conf('P) of double-fold 02 State.xlsx: (3) % S.E. ROUND(..,1) for Central, 2 for State / Pooled; (5), (6), *,
    planned / analysed of Pooled = Central + State, response."""
    est = lambda y, se, sp, sc, n, a: {"YIELD": y, "PCT_SE": se, "SIG_PREV": sp, "SIG_CES": sc, "PLANNED": n,
                                       "ANALYSED": a}
    prev = lambda y, v: {"YIELD": y, "VARIANCE": v}
    rows = {"Central": confidential.agency_row("Central", est("2539", "4.75", "Insignificant", "Significant", "40", "40"),
                                               prev("2601", "17007"), 2113, 2.55),
            "State": confidential.agency_row("State", est("2326", "7.55", "Insignificant", "Insignificant", "40", "38"),
                                             prev("2118", "33872"), 2113, 2.55),
            "Pooled": confidential.agency_row("Pooled", est("2471", "4.02", "Insignificant", "Significant", "", ""),
                                              prev("2440", "11322"), 2113, 2.55)}
    confidential.finish(rows)
    got = {a: (r["prev_se"], round(r["d_prev"], 2), round(r["d_ces"], 2), r["star_ces"], r["planned"], r["analysed"],
               r["response"]) for a, r in rows.items()}
    assert got == {"Central": (5.0, -2.38, 20.16, "*", 40, 40, 100.0), "State": (8.69, 9.82, 10.08, "", 40, 38, 95.0),
                   "Pooled": (4.36, 1.27, 16.94, "*", 80, 78, 97.5)}
    res = confidential.ConfidentialResult(ST, "2024-25", "1", "KHARIF", "15", "GROUNDNUT", rows, "2023-24",
                                          {"REASONS": "", "REMARKS": ""})
    form = confidential.layout(res)
    at = {(b.row + 1, b.col): b.cell for b in form.boxes}                     # sheet row; B = 1 … W = 22
    assert (at[(14, 3)].text, at[(14, 5)].text, at[(14, 9)].text, at[(14, 16)].text, at[(14, 19)].text) == (
        "2539", "4.75", "5.00", "-2.38", "*")
    assert (at[(18, 21)].text, at[(18, 22)].text, at[(10, 11)].text, at[(11, 7)].text) == ("78", "97.5", "2023-24",
                                                                                         "2023-24")
    assert at[(22, 11)].edit and at[(23, 11)].edit                             # the two remark lines


def _excel_installed() -> bool:
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "Excel.Application"))
        return True
    except (ImportError, OSError):
        return False


@pytest.mark.skipif(not _excel_installed(), reason="Microsoft Excel is not installed")
def test_estimate_pdf_has_every_sheet_in_order(tmp_path):
    """Save Estimate PDF (6.5): all sheets of the workbook, first to last, in one PDF (Excel through PowerShell)."""
    import re
    from krishi_soft.core import office
    book = excel.write_sheets(tmp_path / "03_KHARIF_JOWAR.xlsx", {
        "Confidential": [("title", "FIRST SHEET")], "IA": [("title", "SECOND SHEET")],
        "Compiled (C_0311)": [("title", "THIRD SHEET")]}, order=["Confidential", "IA"])
    pdf = office.excel_to_pdf(book, tmp_path / "03_KHARIF_JOWAR.pdf")
    data = pdf.read_bytes()
    assert pdf.name == "03_KHARIF_JOWAR.pdf" and data.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page(?!s)", data)) == 3                 # one page per sheet
    assert not [p for p in tmp_path.iterdir() if p.suffix == ".pdf" and p != pdf]   # no temp file left
    with pytest.raises(FileNotFoundError):
        office.excel_to_pdf(tmp_path / "missing.xlsx", tmp_path / "x.pdf")
