"""Module 7.2 Tables, 7.3 Annexures, 7.4 Charts: end to end on a small state, and the formula model against the
reference workbooks (test-data/05_annexures, read only)."""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pytest

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.uid import cropcode_from_exptid, ml_uid, schedule_uid
from krishi_soft.core.xlcalc import ArraySheet, FormulaSheet, XLError
from krishi_soft.modules.m07_status_report import charts, inputs, rc7, report, report_model
from krishi_soft.modules.m07_status_report.status_sheets import _coord

from conftest import REPO_ROOT, ml_row, rc7_row

ST, YR = "Tamil Nadu", "2025-26"
REF = REPO_ROOT / "test-data" / "05_annexures" / "TAMILNADU(RB)-(D)Bilingual"
NAMES = {"14": ("SUGARCANE", "गन्ना"), "03": ("JOWAR", "ज्वार-असिंचित")}


@pytest.fixture
def season(sandbox):
    lookups.ensure_states({"33": ("TAMIL NADU", "TN")})
    ml = []
    for sample, code, n in [("1", "1400", 3), ("1", "0311", 2), ("2", "1400", 1)]:
        for i in range(n):
            nm, hi = NAMES[code[:2]]
            ml.append(ml_row(SAMPLE=sample, CROPCODE=code, EXPT=str(i + 1), CROP_CD=code[:2], CROP_NM=nm,
                             HCROPNAME=hi, HSTATENAME="तमिलनाडु", HSEASONNAME="खरीफ",
                             EXPTID=f"{sample}3301{code}{i + 1:03d}"[:12]))
    ml = pd.DataFrame(ml)
    ml["UID"] = [ml_uid(r) for r in ml.to_dict("records")]
    repo.save(ml, paths.masterlist_file(ST, YR))
    rows = pd.DataFrame([
        rc7_row(EXPTID="133010114001", CROP="14", EXPNO="1", QTYP="5000", CONFAC=""),
        rc7_row(EXPTID="133010114002", CROP="14", EXPNO="2", QTYP="7000"),
        rc7_row(EXPTID="133010103001", CROP="03", EXPNO="1", STAGIN="3"),
        rc7_row(EXPTID="233010114001", CROP="14", ST="2"),
    ]).fillna("")
    rows["CROPCODE"] = rows.EXPTID.map(cropcode_from_exptid)
    rows["UID"] = [schedule_uid(r) for r in rows.to_dict("records")]
    repo.save(rows, repo.schedule_table_file(ST, YR, repo.RC7))
    rc7.generate(ST, YR, "1")
    return sandbox


def test_context_crops_and_names(season):
    ctx = inputs.context(ST, YR, "1")
    assert [(c.code, c.name, c.hindi) for c in ctx.crops] == [(14, "SUGARCANE", "गन्ना"), (3, "JOWAR", "ज्वार")]
    assert (ctx.state_upper, ctx.state_code, ctx.season_name, ctx.season_hindi) == ("TAMIL NADU", 33, "KHARIF", "खरीफ")
    assert inputs.hindi_crop(["कपास-असिंचित-ए", "कपास-सिंचित-बी"]) == "कपास"
    assert inputs.hindi_crop(["धान-कार"]) == "धान-कार"


def test_tables(season):
    res = report.generate_tables(ST, YR, "1")
    assert res.path == paths.status_report_dir(ST, YR, "KHARIF") / "Tables.xlsx"
    assert any("2024-25" in w for w in res.warnings)                  # no previous-year RC7.csv
    wb = openpyxl.load_workbook(res.path)
    assert wb.sheetnames[:3] == ["RC7-Y1", "RC7-Y2", "RC7-Y3"] and "Table Y-10(I)" in wb.sheetnames
    ws = wb["RC7-Y1"]
    assert [ws.cell(8, c).value for c in range(1, 8)] == ["SUGARCANE (14)", 3, 2, 0, 0, 0, 1]
    assert [ws.cell(9, c).value for c in range(1, 8)] == ["JOWAR (3)", 2, 0, 0, 1, 0, 1]
    assert [ws.cell(23, c).value for c in range(2, 8)] == [5, 2, 0, 1, 0, 2]          # ALL CROPS
    assert ws.cell(3, 2).value == "YEAR:2025-26" and ws.cell(32, 1).value == "SUGARCANE (14)"   # State block
    assert ws.column_dimensions["A"].width > 15 and ws.merged_cells.ranges            # the template's layout
    assert res.sheets == wb.sheetnames
    credits = [(w.title, c.coordinate) for w in wb.worksheets for row in w.iter_rows() for c in row
               if isinstance(c.value, str) and "developed by" in c.value.lower()]
    assert credits == []                                                              # author lines left out
    tpl = openpyxl.load_workbook(paths.status_tables_template())
    assert report.strip_credits(tpl) == 0                                             # not in the template either


def test_annexures_and_charts(season):
    crops = []
    for y, cd, sample, yld, se, ces in [("2025-26", "14", "Central", 70000, 5.5, ""), ("2025-26", "14", "State", 68000, 6, ""),
                                        ("2025-26", "14", "Pooled", 69000, 4.1, 65000), ("2023-24", "03", "Pooled", 1500, 7, "")]:
        crops.append((y, {"SEASON_CODE": "1", "CROP_CD": cd, "SAMPLE": sample, "YIELD": str(yld), "PCT_SE": str(se),
                          "CES_yield": str(ces), "CES_%SE": "3" if ces else ""}))
    for y in {c[0] for c in crops}:
        repo.save(pd.DataFrame([r for yy, r in crops if yy == y]), paths.all_crops_file(ST, y, "KHARIF"))
    res = report.generate_annexures(ST, YR, "1")
    ws = openpyxl.load_workbook(res.path)["Annex-XXV"]
    assert "Annex-XIX" in ws.parent.sheetnames and ws.parent.sheetnames[-1] == "Annex-XXV"
    assert ws.cell(10, 3).value.endswith("YEAR 2025-26") and ws.cell(10, 8).value.endswith("YEAR 2024-25")
    assert ws.cell(11, 1).value.endswith("SUGARCANE")
    assert [ws.cell(r, 3).value for r in (11, 12, 13)] == [70000, 68000, 69000]
    assert ws.cell(13, 4).value == 4.1
    assert [ws.cell(11, c).value for c in (5, 6, 7)] == [65000, 3, 6.15]               # CES, delta %: merged boxes
    assert ws.cell(62, 3).value == 1500                                                 # JOWAR, 2023-24 (block 2)

    ch = charts.generate(ST, YR, "1")
    assert [t.name for t in ch.trends] == ["SUGARCANE", "JOWAR"]
    sug = ch.trends[0]
    assert sug.years == ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
    assert sug.ics[-1] == 69000 and sug.ces[-1] == 65000 and ch.trends[1].ics[2] == 1500
    wb = openpyxl.load_workbook(ch.path)
    assert wb.sheetnames == ["Chart-V"] and len(wb["Chart-V"]._charts) == 2


def test_charts_without_annexures_or_yields(season):
    """F51: charts read the yields of each year's All_Crops.csv — no Annexures.xlsx needed; none -> a warning."""
    ch = charts.generate(ST, YR, "1")
    assert ch.path.exists() and any("on 7.3 Annexures" in w for w in ch.warnings)


def test_typed_five_year_yields_saved_and_charted(season):
    """F51 – F53: typed values -> each year's All_Crops.csv (estimate row, SOURCE 'entered in 7.3') -> charts; computed
    ICS locked; bad text refused; 6.3 / 6.4 read them; 6.5 not 'ready' on typed rows."""
    from krishi_soft.modules.m06_estimates import confidential, info, store
    from krishi_soft.modules.m07_status_report import yields
    repo.save(pd.DataFrame([{"SEASON_CODE": "1", "CROP_CD": "14", "SAMPLE": "Pooled", "YIELD": "69000", "PCT_SE": "4.1",
                             "SOURCE": "6.4 T-test", "FOLD": "double"}]), paths.all_crops_file(ST, YR, "KHARIF"))
    t = yields.load(ST, YR, "1")
    assert t.years == ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
    assert [(c.crop_cd, c.name, c.pooled) for c in t.crops] == [("14", "SUGARCANE", "Pooled"), ("03", "JOWAR", "Pooled")]
    assert t.values[("14", "2025-26", "Pooled")] == "69000(4.10)" and ("14", "2025-26", "Pooled") in t.locked
    with pytest.raises(ValueError, match="JOWAR 2023-24 Pooled: 'abc'"):
        yields.check(t, {("03", "2023-24", "Pooled"): "abc"})
    typed = {k: "" for k in t.values if k[0] == "03"}
    typed.update({("03", "2024-25", "Pooled"): "1500(7)", ("03", "2024-25", "CES"): "1450(3.5)",
                  ("03", "2023-24", "Pooled"): "1400", ("03", "2023-24", "CES"): "NA", ("03", "2025-26", "Pooled"): "1600",
                  ("14", "2025-26", "Pooled"): "1", ("14", "2025-26", "CES"): "65000"})        # locked ICS ignored
    changes = yields.check(t, typed)
    assert set(changes) == {("03", "2024-25", "Pooled"), ("03", "2024-25", "CES"), ("03", "2023-24", "Pooled"),
                            ("03", "2023-24", "CES"), ("03", "2025-26", "Pooled"), ("14", "2025-26", "CES")}
    assert yields.save(t, changes, "entered in 7.3") == 6
    row = store.crop_row(store.all_crops(ST, "2024-25", "KHARIF"), "1", "03", "Pooled")
    assert (row["YIELD"], row["PCT_SE"], row["VARIANCE"], row["SOURCE"], row["CES_yield"], row["CES_%SE"],
            row["ID"]) == ("1500", "7", "11025", "entered in 7.3", "1450", "3.5", "33_2024-25_1_3_03")
    cur = store.crop_row(store.all_crops(ST, YR, "KHARIF"), "1", "14", "Pooled")
    assert (cur["YIELD"], cur["SOURCE"], cur["CES_yield"]) == ("69000", "6.4 T-test", "65000")    # computed kept
    again = yields.load(ST, YR, "1")
    assert again.values[("03", "2024-25", "Pooled")] == "1500(7.00)" and again.values[("03", "2023-24", "CES")] == "NA"
    assert yields.check(again, {("03", "2024-25", "Pooled"): "1500(7.00)", ("03", "2024-25", "CES"): "1450(3.50)"}) == {}

    ch = charts.generate(ST, YR, "1")
    jowar = [x for x in ch.trends if x.name == "JOWAR"][0]
    assert jowar.ics == [None, None, 1400, 1500, 1600] and jowar.ces == [None, None, None, 1450, None]
    assert [x.ces[-1] for x in ch.trends if x.name == "SUGARCANE"] == [65000]

    # picked up by Module 6: 6.3 five-year table, 6.4 previous year + CES; 6.5 not ready on a typed yield
    assert info.five_row(ST, "2024-25", "1", "KHARIF", "03", "Pooled") == {"YEAR": "2024-25", "ICS": "1500(7.00)",
                                                                          "CES": "1450(3.50)"}
    assert store.latest_ces(ST, YR, "1", "KHARIF", "03")[:3] == ("1450", "3.5", "2024-25")
    assert not confidential.ready(ST, YR, "1", "KHARIF", "03")


def test_annexure_xxv_from_typed_central_state_pooled_ces(season):
    """F52: the 7.3 page fills / corrects Central, State, Pooled and CES of each crop for 5 years, saves them in
    All_Crops.csv ('entered in 7.3'), then Annexures.xlsx is made from them."""
    from krishi_soft.modules.m06_estimates import store
    from krishi_soft.modules.m07_status_report import yields
    t = yields.load(ST, YR, "1")
    assert {line for (_, _, line) in t.values} == {"Central", "State", "Pooled", "CES"}
    typed = {("14", "2024-25", "Central"): "70000(5.5)", ("14", "2024-25", "State"): "68000(6)",
             ("14", "2024-25", "Pooled"): "69000(4.1)", ("14", "2024-25", "CES"): "65000(3)"}
    assert yields.save(t, yields.check(t, typed), "entered in 7.3") == 4
    df = store.all_crops(ST, "2024-25", "KHARIF")
    assert list(df["SAMPLE"]) == ["Central", "State", "Pooled"] and set(df["SOURCE"]) == {"entered in 7.3"}
    assert set(df["CES_yield"]) == {"65000"}                         # CES on every estimate row of the crop
    res = report.generate_annexures(ST, YR, "1")
    ws = openpyxl.load_workbook(res.path)["Annex-XXV"]
    assert ws.cell(10, 8).value.endswith("YEAR 2024-25")             # block 1, right: the previous year
    assert [ws.cell(r, 8).value for r in (11, 12, 13)] == [70000, 68000, 69000]
    assert [ws.cell(r, 9).value for r in (11, 12, 13)] == [5.5, 6, 4.1]
    assert [ws.cell(11, c).value for c in (10, 11, 12)] == [65000, 3, 6.15]


# ---------------------------------------------------------------- the model = the reference workbooks
def _values(file: str, sheet: str) -> dict:
    wb = openpyxl.load_workbook(REF / file, read_only=True, data_only=True)
    out = {(c.row, c.column): c.value for row in wb[sheet].iter_rows() for c in row
           if hasattr(c, "coordinate") and c.value is not None}
    wb.close()
    return out


def _rc7(vals: dict) -> ArraySheet:
    cols = {}
    for (r, c), v in vals.items():
        cols.setdefault(c, np.full(5002, None, dtype=object))[r] = float(v) if isinstance(v, (int, float)) else v
    return ArraySheet(cols)


def _same(a, b) -> bool:
    if isinstance(a, XLError) or (isinstance(b, str) and b.startswith("#")):
        return str(a) == str(b)
    if a in (None, "") and b in (None, ""):
        return True
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= 1e-6 * max(1, abs(b))
    return a == b


@pytest.mark.skipif(not REF.exists(), reason="reference workbooks not present")
def test_model_reproduces_the_reference_workbooks(sandbox):
    cy, py = "CY State Details & Capital-N.xlsx", "PY State Details & Capital-N .xlsx"
    eng = report_model.engine({
        "SD_CY": {"RC-7": _rc7(_values(cy, "RC-7")), "Crops": FormulaSheet("SD_CY", "Crops", _values(cy, "Crops"))},
        "SD_PY": {"RC-7(PY)": _rc7(_values(py, "RC-7(PY)")),
                  "Crops(PY)": FormulaSheet("SD_PY", "Crops(PY)", _values(py, "Crops(PY)"))}})
    model = report_model.load_model()["books"]
    checked = 0
    for alias, sheet in [("CY1", "Table-Y1(o)"), ("CY1", "Table-Y4(o)"), ("CY1", "Table-Y7(o)"), ("CY1", "Table-Y11(o)"),
                         ("PY1", "Table-Y3(o)"), ("TY", "Table Y-9(I)"), ("TA", "Annex-19"), ("TA", "Annex-21")]:
        cached = _values(model[alias]["file"], sheet)
        for k, raw in model[alias]["sheets"][sheet].items():
            if isinstance(raw, str) and raw.startswith("="):
                rc = _coord(k)
                assert _same(eng.value(alias, sheet, *rc), cached.get(rc)), (alias, sheet, k)
                checked += 1
    assert checked > 8000 and not eng.missing


def test_annexures_page_saves_typed_yields_then_generates(season, monkeypatch):
    """F52 on the screen: the 7.3 page shows every Annex-XXV line; typed values are saved, then Annexures.xlsx is made;
    an unreadable value stops the run with nothing saved."""
    import tkinter as tk
    from types import SimpleNamespace
    from krishi_soft.modules.m06_estimates import store
    from krishi_soft.modules.m07_status_report import page_reports
    errors = []
    monkeypatch.setattr(page_reports, "show_error", lambda title, e: errors.append(str(e)))
    root = tk.Tk()
    root.withdraw()
    try:
        app = SimpleNamespace(ctx=SimpleNamespace(state=ST, year=YR),
                              run_task=lambda text, job, done: done(job(None), None))
        page = page_reports.AnnexuresPage(root, app)
        ylds = [k for k in page.vars if len(k) == 3]
        assert {k[2] for k in ylds} == {"Central", "State", "Pooled", "CES"}
        assert len(ylds) == 2 * 4 * 5                                       # 2 crops x 4 lines x 5 years
        assert [page.book.tab(i, "text") for i in range(4)] == [
            "Annex-XVI · Training", "Annex-XVII · Crop-wise response", "Annex-XVIII · Supervision",
            "Annex-XXV · 5-year yields"]
        # Annex-XVII's CES box is the Annex-XXV CES box (one value on both tabs)
        page.entries[("XVII-CES", "03", YR, "CES")].insert(0, "1300")
        assert page.vars[("03", YR, "CES")].get() == "1300"
        page.entries[("XVIII", YR, "", "PLANNED")].insert(0, "9473")
        page.entries[("03", "2023-24", "State")].insert(0, "x1")
        page._run()
        assert errors and "JOWAR 2023-24 State: 'x1'" in errors[0]
        assert not paths.all_crops_file(ST, "2023-24", "KHARIF").exists()   # nothing saved
        page.entries[("03", "2023-24", "State")].delete(0, "end")
        page.entries[("03", "2023-24", "State")].insert(0, "1450(6.2)")
        page._run()
        assert "3 value(s) saved" in page.status.cget("text")
        r = store.crop_row(store.all_crops(ST, "2023-24", "KHARIF"), "1", "03", "State")
        assert (r["YIELD"], r["PCT_SE"], r["SOURCE"]) == ("1450", "6.2", "entered in 7.3")
        ws = openpyxl.load_workbook(paths.annexures_file(ST, YR, "KHARIF"))["Annex-XXV"]
        assert ws.cell(57 + 3 + 1, 3).value == 1450                       # block 2 (2023-24), JOWAR, State
        assert page.entries[("03", "2023-24", "State")].get() == "1450(6.20)"   # reloaded from the file
        charts_page = page_reports.ChartsPage(root, app)                    # F53: no data entry on Charts
        assert not hasattr(charts_page, "vars") and not isinstance(charts_page, page_reports.AnnexuresPage)
    finally:
        root.destroy()


def test_annex_xvi_xvii_xviii_saved_per_year_and_written(season):
    """F54: Annex-XVI / XVII / XVIII typed for this and the previous year -> Annex_*.csv of each year -> next year the
    previous-year values come from there; written into Annexures.xlsx (headings, %, CES yield of Annex-XXV)."""
    from krishi_soft.modules.m07_status_report import annex_manual, yields
    t = annex_manual.load(ST, YR, "1")
    assert t.years == [YR, "2024-25"] and t.values[("XVI", YR, "", "AGENCY")] == annex_manual.DEFAULT_AGENCY
    with pytest.raises(ValueError, match="Annex-XVII 2024-25 JOWAR Planned: 'lots'"):
        annex_manual.check(t, {("XVII", "2024-25", "03", "PLANNED"): "lots"})
    typed = {("XVI", YR, "", "CENTRES_SASA"): "12", ("XVI", YR, "", "TOTAL_CALLED"): "na",
             ("XVI", "2024-25", "", "TOTAL_TRAINED"): "1,250",
             ("XVII", YR, "03", "PLANNED"): "400", ("XVII", YR, "03", "ANALYSED"): "380",
             ("XVII", "2024-25", "14", "PLANNED"): "NA",
             ("XVIII", YR, "", "PLANNED"): "9473", ("XVIII", YR, "", "SUPERVISED_TOTAL"): "8930",
             ("XVIII", YR, "", "SUPERVISED_HARVEST"): "NA", ("XVI", YR, "", "NSO_TRAINED"): ""}
    changes = annex_manual.check(t, typed)
    assert changes[("XVI", YR, "", "TOTAL_CALLED")] == "NA" and changes[("XVI", "2024-25", "", "TOTAL_TRAINED")] == "1250"
    assert ("XVI", YR, "", "NSO_TRAINED") not in changes                     # unchanged (empty)
    assert annex_manual.save(t, changes) == 9
    f = paths.annex_input_file(ST, "2024-25", "KHARIF", "XVI")
    assert f.exists() and f.read_bytes()[:3] == bytes([0xEF, 0xBB, 0xBF])            # utf-8-sig
    xvii = pd.read_csv(paths.annex_input_file(ST, YR, "KHARIF", "XVII"), dtype=str, keep_default_na=False)
    assert list(xvii[["CROP_CD", "CROP_NM", "PLANNED", "ANALYSED"]].itertuples(index=False, name=None)) == [
        ("03", "JOWAR", "400", "380")]
    assert annex_manual.check(annex_manual.load(ST, YR, "1"), typed) == {}  # as saved

    # next year: this year's values are the previous-year columns
    import dataclasses
    from krishi_soft.modules.m07_status_report import inputs
    nxt = annex_manual.load(ST, "2026-27", "1", dataclasses.replace(inputs.context(ST, YR, "1"), year="2026-27"))
    assert nxt.years == ["2026-27", YR] and nxt.values[("XVIII", YR, "", "PLANNED")] == "9473"
    assert nxt.values[("XVII", YR, "03", "ANALYSED")] == "380" and nxt.values[("XVI", "2026-27", "", "CENTRES_SASA")] == ""

    # the workbook
    yt = yields.load(ST, YR, "1")
    yields.save(yt, yields.check(yt, {("03", YR, "CES"): "1450(3.5)", ("03", "2024-25", "CES"): "NA"}), "entered in 7.3")
    res = report.generate_annexures(ST, YR, "1")
    assert res.sheets[:4] == ["Annex-XVI", "Annex-XVII", "Annex-XVIII", "Annex-XIX"]
    wb = openpyxl.load_workbook(res.path)
    ws = wb["Annex-XVI"]
    assert ws["A4"].value == f"TRAINING OF PRIMARY WORKERS DURING THE YEAR {YR} & 2024-25"
    assert [ws.cell(11, c).value for c in (1, 3, 7)] == [YR, 12, "NA"] and ws.cell(13, 8).value == 1250
    assert "TAMIL NADU" in ws["A2"].value
    ws = wb["Annex-XVII"]
    assert (ws["B4"].value, ws["F4"].value) == (YR, "2024-25") and "SEASON: KHARIF" in ws["A9"].value
    rows = {ws.cell(r, 1).value.split("/ ")[-1]: r for r in range(10, 12)}
    j = rows["JOWAR"]
    assert [ws.cell(j, c).value for c in range(2, 6)] == [400, 380, 95.0, "1450(3.50)"]
    assert ws.cell(j, 9).value == "NA" and ws.cell(rows["SUGARCANE"], 6).value == "NA"
    assert ws.row_dimensions[12].hidden and ws.row_dimensions[20].hidden and not ws.row_dimensions[10].hidden
    ws = wb["Annex-XVIII"]
    assert [ws.cell(9, c).value for c in (2, 3, 4)] == [9473, "8930 (94.27)", "NA"] and ws.row_dimensions[10].hidden


def test_annex_xvii_added_crop_rows(season, monkeypatch):
    """F55: Annex-XVII takes as many crops as the CES data has — rows added on the page (name, planned, analysed,
    CES yield), saved in Annex_XVII.csv, read back next time; the sheet grows past its 10 rows; x removes a row."""
    import dataclasses
    import tkinter as tk
    from types import SimpleNamespace
    from krishi_soft.modules.m07_status_report import annex_manual, inputs, page_reports
    t = annex_manual.load(ST, YR, "1")
    rows = [t.add_row() for _ in range(11)]                       # 2 Master List crops + 11 added = 13 rows
    typed = {("XVII", "", rid, "CROP_NM"): f"CROP{n}" for n, rid in enumerate(rows, start=1)}
    typed.update({("XVII", YR, rows[0], "PLANNED"): "50", ("XVII", YR, rows[0], "ANALYSED"): "45",
                  ("XVII", YR, rows[0], "CES_YIELD"): "820(4)", ("XVII", "2024-25", rows[10], "CES_YIELD"): "NA",
                  ("XVII", YR, "03", "PLANNED"): "400"})
    with pytest.raises(ValueError, match="is in two rows"):
        annex_manual.check(t, {**typed, ("XVII", "", rows[1], "CROP_NM"): "jowar"})
    with pytest.raises(ValueError, match="no crop name"):
        annex_manual.check(t, {**typed, ("XVII", "", rows[0], "CROP_NM"): ""})
    with pytest.raises(ValueError, match="CROP1 CES yield"):
        annex_manual.check(t, {**typed, ("XVII", YR, rows[0], "CES_YIELD"): "8x"})
    annex_manual.save(t, annex_manual.check(t, typed))
    df = pd.read_csv(paths.annex_input_file(ST, YR, "KHARIF", "XVII"), dtype=str, keep_default_na=False)
    assert len(df) == 12 and df.iloc[1][["CROP_CD", "CROP_NM", "PLANNED", "CES_YIELD"]].tolist() == [
        "", "CROP1", "50", "820(4.00)"]
    again = annex_manual.load(ST, YR, "1")
    assert [x[2] for x in annex_manual.xvii_rows(again)][:4] == ["SUGARCANE", "JOWAR", "CROP1", "CROP2"]
    assert again.values[("XVII", "2024-25", again.added[10], "CES_YIELD")] == "NA"
    nxt = annex_manual.load(ST, "2026-27", "1", dataclasses.replace(inputs.context(ST, YR, "1"), year="2026-27"))
    assert len(nxt.added) == 11 and nxt.values[("XVII", YR, nxt.added[0], "ANALYSED")] == "45"

    res = report.generate_annexures(ST, YR, "1")
    ws = openpyxl.load_workbook(res.path)["Annex-XVII"]
    assert [ws.cell(r, 1).value for r in (10, 12, 22)] == ["गन्ना/ SUGARCANE", "CROP1", "CROP11"]   # 3 rows inserted
    assert [ws.cell(12, c).value for c in range(2, 6)] == [50, 45, 90.0, "820(4.00)"] and ws.cell(22, 9).value == "NA"
    assert ws.cell(22, 1).border.bottom.style == "thin" and not ws.row_dimensions[22].hidden
    assert all(ws.row_dimensions[r].hidden for r in range(23, 34)) and ws.print_area.endswith("$I$34")
    assert "A23:I23" in {str(m) for m in ws.merged_cells.ranges}                          # 2nd season heading moved

    # on the page: x removes CROP11, + Add crop row adds an empty one (not saved without a name)
    monkeypatch.setattr(page_reports, "show_error", lambda title, e: None)
    root = tk.Tk()
    root.withdraw()
    try:
        app = SimpleNamespace(ctx=SimpleNamespace(state=ST, year=YR), run_task=lambda text, job, done: done(job(None), None))
        page = page_reports.AnnexuresPage(root, app)
        assert len(page.added_rows) == 11
        page._remove_row(page.added_rows[-1])
        page._add_row()
        page._add_row()
        page.vars[("XVII", "", page.added_rows[-1], "CROP_NM")].set("HORSEGRAM")
        page.vars[("XVII", YR, page.added_rows[-1], "PLANNED")].set("30")
        page._run()
        names = annex_manual.load(ST, YR, "1").values
        crops = sorted(v for k, v in names.items() if k[3] == "CROP_NM" and v)
        assert "CROP11" not in crops and "HORSEGRAM" in crops and len(crops) == 11
        assert len(page.added_rows) == 11                               # reloaded: the empty added row is gone
    finally:
        root.destroy()
