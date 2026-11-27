import pandas as pd

from krishi_soft.core.report import RunReport
from krishi_soft.modules.m02_import_schedules.service import _keyed_rc7

from conftest import rc7_row


def test_yr_is_stored_as_end_year_and_uid_unchanged():
    rc7 = pd.DataFrame([rc7_row(YR="2025"), rc7_row(YR="2024", EXPTID="133010114002", EXPNO="2")])
    out = _keyed_rc7(rc7, RunReport("t"), "x.mdb")
    assert out["YR"].tolist() == ["2026", "2025"]                       # 2025-26 -> 2026, 2024-25 -> 2025
    assert out["_YEAR"].tolist() == ["2025-26", "2024-25"]              # folder year unchanged
    assert out["UID"].tolist() == ["33_2026_1_1_1400_1_1_1", "33_2025_1_1_1400_1_1_2"]   # matches Master List UID


def test_rows_without_valid_year_are_not_imported():
    rep = RunReport("t")
    out = _keyed_rc7(pd.DataFrame([rc7_row(YR="")]), rep, "x.mdb")
    assert out.empty and rep.has_errors
