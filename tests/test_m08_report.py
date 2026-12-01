"""Module 8.2 Tables, 8.3 Annexures, 8.4 Charts: end to end on a small state, and the formula model against the
reference workbooks (test-data/05_annexures, read only)."""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pytest

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.uid import cropcode_from_exptid, ml_uid, schedule_uid
from krishi_soft.core.xlcalc import ArraySheet, FormulaSheet, XLError
from krishi_soft.modules.m08_status_report import charts, inputs, rc7, report, report_model
from krishi_soft.modules.m08_status_report.status_sheets import _coord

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


def test_charts_need_annexures(season):
    with pytest.raises(ValueError, match="8.3"):
        charts.generate(ST, YR, "1")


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
