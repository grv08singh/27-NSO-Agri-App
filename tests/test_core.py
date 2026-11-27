import pandas as pd

from krishi_soft.core import paths
from krishi_soft.core.codes import clean, crop4, crop_cd, strip_zeros
from krishi_soft.core.csv_store import replace_groups
from krishi_soft.core.schedule_rules import after_edit, first_aff, out_of_sync, same
from krishi_soft.core.uid import cropcode_from_exptid, ml_uid, schedule_uid
from krishi_soft.core.years import label_from_rc7_yr, normalize_label, uid_token, year_from_filename

from conftest import ml_row, rc7_row


def test_codes():
    assert strip_zeros("01") == "1" and strip_zeros("0") == "0" and strip_zeros("") == ""
    assert crop4("623") == "0623" and crop4("1400") == "1400"
    assert crop_cd("0311") == "03" and crop_cd("311") == "03" and crop_cd("1400") == "14" and crop_cd("9100") == "91"
    assert clean(12.0) == "12" and clean(" 1.0 ") == "1" and clean(None) == "" and clean(float("nan")) == ""


def test_years():
    assert normalize_label("2025-26") == "2025-26" and normalize_label("2025-2026") == "2025-26"
    assert normalize_label("2025-27") is None
    assert year_from_filename("ML_2.0_AP_2025-26.xlsx") == "2025-26"
    assert year_from_filename("MASTER_LIST_25-26_Zaid.xlsx") == "2025-26"
    assert year_from_filename("Master list.xlsx") is None
    assert label_from_rc7_yr("2025") == "2025-26" and uid_token("2025-26") == "2026"


def test_uids_match_between_master_list_and_rc7():
    r = rc7_row()
    r["CROPCODE"] = cropcode_from_exptid(r["EXPTID"])
    assert ml_uid(ml_row()) == schedule_uid(r) == "33_2026_1_1_1400_1_1_1"
    assert ml_uid(ml_row(CROPCODE="623")) == "33_2026_1_1_0623_1_1_1"     # crop code stays 4-digit
    assert ml_uid(ml_row(DISTRICT="")) == ""


def test_paths_come_from_config(sandbox):
    assert paths.masterlist_file("Tamil Nadu", "2025-26") == (
        sandbox / "artifacts" / "a01_MasterList_db" / "Tamil Nadu" / "MasterList_Tamil Nadu_2025-26.csv")
    assert paths.masterlist_year_regex().match("MasterList_Tamil Nadu_2025-26.csv").group("year") == "2025-26"


def test_replace_groups_replaces_all_rows_of_a_uid():
    old = pd.DataFrame({"UID": ["a", "a", "b"], "SRL": ["1", "2", "1"]})
    new = pd.DataFrame({"UID": ["a"], "SRL": ["1"]})
    out = replace_groups(old, new)
    assert sorted(zip(out.UID, out.SRL)) == [("a", "1"), ("b", "1")]


def test_field_sync_rules():
    row = {"CROPCODE": "1400", "WEIGHT": "361", "NETWEIGHT": "360000", "QTYG": "360", "QTYP": "360000"}
    r = after_edit(row, "WEIGHT", "33")
    assert (r["NETWEIGHT"], r["QTYG"], r["QTYP"]) == ("361000", "361", "361000")
    potato = {"CROPCODE": "2000", "WEIGHT": "2", "L1": "4", "L2": "6"}
    assert after_edit(potato, "WEIGHT", "21")["NETWEIGHT"] == "2000"
    assert same("6.175000000000001", "6.175") and not same("10.26", "15.26")
    assert first_aff("4,9") == "4"
    ok = {"CROPCODE": "1400", "WEIGHT": "6.175", "QTYG": "6.175000000000001", "NETWEIGHT": "6175",
          "QTYP": "6175", "CROPCOND": "3", "CROPCON": "3", "AFF": "3,4", "AFFECT": "3"}
    assert out_of_sync(ok, "33") == []
    assert [f for f, _ in out_of_sync({**ok, "QTYG": "5"}, "33")] == ["QTYG"]
