import pandas as pd
from krishi_soft.core import lookups, paths, repo
from krishi_soft.modules.m01_master_list import service

from conftest import ml_row, write_excel


def _import(sandbox, sheets, name="ML_TN_2025-26.xlsx"):
    write_excel(sandbox / "Import_MasterList" / name, sheets)
    return service.import_master_lists()


def test_import_derives_columns_and_skips_wrong_year(sandbox):
    rows = [ml_row(), ml_row(EXPT="2", EXPTID="133010114002"), ml_row(CROPCODE="311", EXPTID="133010103111")]
    stale = [ml_row(YEAR="2022-23")]
    rep = _import(sandbox, {"FINAL": rows, "Sheet1": rows, "Old": stale})

    ml = repo.load_masterlist("Tamil Nadu", "2025-26")
    assert len(ml) == 3                                       # duplicates across sheets merged
    first = ml[ml.UID == "33_2026_1_1_1400_1_1_1"].iloc[0]
    assert (first.CROP_CD, first.CROP_NM) == ("14", "SUGARCANE")
    assert ml[ml.CROPCODE == "0311"].iloc[0].CROP_CD == "03"
    assert first.TIMESTAMP
    errors = [i["ERROR"] for i in rep.issues if i["LEVEL"] == "ERROR"]
    assert any("2022-23" in e and "not imported" in e for e in errors)
    warnings = [i["ERROR"] for i in rep.issues if i["LEVEL"] == "WARNING"]
    assert any("duplicate row removed" in w and "1211" in w and "COTTON_A_UI" in w for w in warnings)
    info_rows = (sandbox / "artifacts" / "a00_common_db" / "crop_info.csv").read_text(encoding="utf-8-sig")
    assert info_rows.count(",1211,") == 1 and "MAIZE_UI" in info_rows   # first row for the key kept
    assert rep.saved_to is not None and rep.saved_to.exists()
    assert lookups.state_name("33") == "Tamil Nadu"
    assert repo.masterlist_years() == ["2025-26"]


def test_imported_files_move_to_processed(sandbox):
    write_excel(sandbox / "Import_MasterList" / "no year.xlsx", {"S": [ml_row()]})
    (sandbox / "Import_MasterList" / "TN").mkdir()
    rep = _import(sandbox, {"S": [ml_row()]}, name="TN/ML_TN_2025-26.xlsx")
    done = list((sandbox / "Import_MasterList" / "_Processed").rglob("*.xlsx"))
    assert [p.relative_to(p.parents[1]).as_posix() for p in done] == ["TN/ML_TN_2025-26.xlsx"]   # sub-folder kept
    assert [f.name for f in service.input_files()] == ["no year.xlsx"]       # not read: stays to be fixed
    assert any("moved to" in m for m in rep.messages)
    rep = _import(sandbox, {"S": [ml_row()]}, name="TN/ML_TN_2025-26.xlsx")   # same name again: kept apart
    assert len(list((sandbox / "Import_MasterList" / "_Processed").rglob("ML_TN_2025-26*.xlsx"))) == 2


def test_reimport_keeps_timestamps_of_unchanged_rows(sandbox):
    _import(sandbox, {"S": [ml_row()]})
    ts = repo.load_masterlist("Tamil Nadu", "2025-26").TIMESTAMP.iloc[0]
    rep = _import(sandbox, {"S": [ml_row()]})
    assert repo.load_masterlist("Tamil Nadu", "2025-26").TIMESTAMP.iloc[0] == ts
    assert rep.summary["Saved"].UNCHANGED.iloc[0] == 1


def test_file_without_year_and_bad_codes_are_errors(sandbox):
    write_excel(sandbox / "Import_MasterList" / "no year.xlsx", {"S": [ml_row()]})
    rep = _import(sandbox, {"S": [ml_row(STATE="e")]})
    text = " | ".join(i["ERROR"] for i in rep.issues)
    assert "year missing in file name" in text
    assert "not a number: STATE='e'" in text
    assert not list(paths.masterlist_root().rglob(paths.masterlist_glob().split("/")[-1]))        # no Master List saved
    errors = pd.read_csv(paths.ml_errors_file("Tamil Nadu") if paths.ml_errors_file("Tamil Nadu").exists()
                         else paths.ml_errors_file(), dtype=str, keep_default_na=False)
    assert {"STATE", "YEAR", "FILE", "SHEET", "ROW", "COLUMN", "VALUE", "PROBLEM"} <= set(errors.columns)
    assert errors["PROBLEM"].str.contains("not a number").any()


def test_import_adds_missing_crops_to_crop_info(sandbox):
    before = (sandbox / "artifacts" / "a00_common_db" / "crop_info.csv").read_text(encoding="utf-8")
    rows = [ml_row(), ml_row(SEASONCODE="4", CROPCODE="811", CROPNAME="WHEAT_IR", EXPTID="133010108111"),
            ml_row(SEASONCODE="4", CROPCODE="1211", CROPNAME="COTTON_UI_A", EXPTID="133010112111")]
    rep = _import(sandbox, {"S": rows})
    added = rep.summary["crop_info.csv — added"]
    assert added[["STATE", "SEASON", "CROPCODE", "CROPNAME", "CROP_CD", "CROP_NM", "MAX_WEIGHT"]].values.tolist() == [
        ["33", "4", "0811", "WHEAT_IR", "08", "WHEAT", ""], ["33", "4", "1211", "COTTON_UI_A", "12", "COTTON_A", ""]]
    info = lookups.load_crop_info()
    assert info.max_weight(("33", "1", "1400")) == 500000          # owner's values untouched
    after = (sandbox / "artifacts" / "a00_common_db" / "crop_info.csv").read_text(encoding="utf-8-sig")
    kept = [line for line in before.strip().splitlines() if "COTTON_A_UI" not in line]   # fixture duplicate removed
    assert after.splitlines()[:len(kept)] == kept                  # other existing rows kept, in order
    ml = repo.load_masterlist("Tamil Nadu", "2025-26")
    assert set(ml.CROP_NM) == {"SUGARCANE", "WHEAT", "COTTON_A"}   # new crops get a name on this same import
    assert _import(sandbox, {"S": rows}).summary.get("crop_info.csv — added") is None   # nothing added twice


def test_import_builds_district_info(sandbox):
    f = sandbox / "artifacts" / "a00_common_db" / "district_info.csv"
    rows = [ml_row(HDISTRICTNAME="तिरुवल्लूर"), ml_row(EXPT="2", EXPTID="133010114002"),
            ml_row(DISTRICT="05", DISTRICTNAME="DHARMAPURI", EXPTID="133050114001"),
            ml_row(DISTRICT="05", DISTRICTNAME="DHARMAPURAM", SELORDER="02", EXPTID="133050214001"),
            ml_row(DISTRICT="5", DISTRICTNAME="Dharma puri", SELORDER="03", EXPTID="133050314001")]
    rep = _import(sandbox, {"S": rows})
    added = rep.summary["district_info.csv — added"]
    assert added[["STATE", "STATENAME", "DISTRICT", "DISTRICTNAME"]].values.tolist() == [
        ["33", "Tamil Nadu", "01", "THIRUVALLUR"], ["33", "Tamil Nadu", "05", "DHARMAPURI"]]
    assert added.HDISTRICTNAME.iloc[0] == "तिरुवल्लूर"
    assert any("District 05 of STATE 33" in i["ERROR"] for i in rep.issues)        # spelling variants warned
    f.write_text(f.read_text(encoding="utf-8-sig").replace("THIRUVALLUR", "TIRUVALLUR"), encoding="utf-8")
    rep2 = _import(sandbox, {"S": rows + [ml_row(DISTRICT="07", DISTRICTNAME="SALEM", EXPTID="133070114001")]})
    assert rep2.summary["district_info.csv — added"].DISTRICT.tolist() == ["07"]   # only the new one
    text = f.read_text(encoding="utf-8-sig")
    assert "TIRUVALLUR" in text and "THIRUVALLUR" not in text                      # owner's edit kept


def test_reference_files_have_one_row_per_key(sandbox):
    common = sandbox / "artifacts" / "a00_common_db"
    lines = ["STATE,STATENAME,DISTRICT,DISTRICTNAME,HDISTRICTNAME",
             "33,Tamil Nadu,01,TIRUVALLUR,",
             "33,Tamil Nadu,1,THIRUVALLUR,",          # same key as above ('1' = '01')
             "33,Tamil Nadu,01,TIRUVALLUR,"]          # exact repeat
    (common / "district_info.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rep = _import(sandbox, {"S": [ml_row(), ml_row(EXPT="2", EXPTID="133010114002")]})
    d = lookups.read_csv_str(common / "district_info.csv")
    assert d[["DISTRICT", "DISTRICTNAME"]].values.tolist() == [["01", "TIRUVALLUR"]]   # first kept, 2 removed
    assert sum("district_info.csv: duplicate row removed" in i["ERROR"] for i in rep.issues) == 2
    c = lookups.read_csv_str(common / "crop_info.csv")
    keys = list(zip(c.STATE, c.SEASON.map(lambda v: v.lstrip("0")), c.CROPCODE.str.zfill(4)))
    assert len(keys) == len(set(keys))
    rep2 = _import(sandbox, {"S": [ml_row()]})
    assert not any("duplicate row removed" in i["ERROR"] for i in rep2.issues)       # clean on the next run


def test_crop_info_created_when_missing(sandbox):
    (sandbox / "artifacts" / "a00_common_db" / "crop_info.csv").unlink()
    _import(sandbox, {"S": [ml_row()]})
    assert lookups.load_crop_info().name(("33", "1", "1400")) == "SUGARCANE"


def test_state_taken_from_exptid_when_missing(sandbox):
    row = ml_row()
    row.pop("STATE")
    _import(sandbox, {"S": [row]})
    assert repo.load_masterlist("Tamil Nadu", "2025-26").STATE.iloc[0] == "33"


def test_masterlist_checks_rules():
    from krishi_soft.modules.m01_master_list import checks
    full = dict(ml_row(), HSEASONNAME="खरीफ", HSAMPLENAME="केंद्रीय", HSTATENAME="तमिलनाडु", SROCODE="3321",
                SRONAME="CHENNAI", HSRONAME="चेन्नई", HRONAME="चेन्नई", HDISTRICTNAME="तिरुवल्लूर",
                HCROPNAME="गन्ना", STATUS="", _SHEET="S")
    rows = [dict(full, _ROW="2"), dict(full, EXPT="2", EXPTID="133010114002", _ROW="3")]
    present = set(checks.COLUMN_NAMES) | {"EXPTID"}
    assert checks.check_file(pd.DataFrame(rows), present) == []
    bad = [dict(rows[0], ROCODE="342", DISTRICTNAME="TIRUVALLUR"), dict(rows[1], _ROW="3"),
           dict(rows[1], _ROW="4", SELORDER="31", EXPTID="133013114002"), dict(rows[0], _ROW="5", HCROPNAME="GANNA")]
    found = {(i["ROW"], i["COLUMN"], i["PROBLEM"].split(" (")[0]) for i in checks.check_file(pd.DataFrame(bad), present)}
    assert ("2", "ROCODE", "RO code does not start with the STATE code") in found
    assert ("4", "SELORDER", "Must be 01 to 25") in found
    assert ("5", "HCROPNAME", "Must be written in Hindi") in found
    assert any(r == "2" and c == "DISTRICTNAME" for r, c, _p in found)              # one district, two names
    missing = checks.check_file(pd.DataFrame(rows).drop(columns=["HCROPNAME"]), present - {"HCROPNAME"})
    assert missing[0]["PROBLEM"].startswith("Column(s) missing") and missing[0]["COLUMN"] == "HCROPNAME"


def test_import_saves_ml_errors_and_village_columns(sandbox):
    _import(sandbox, {"S": [ml_row(), ml_row(EXPT="2", EXPTID="133010114002", ROCODE="342")]})
    errors = pd.read_csv(paths.ml_errors_file("Tamil Nadu"), dtype=str, keep_default_na=False)
    assert errors.STATE.unique().tolist() == ["33"] and errors.YEAR.unique().tolist() == ["2025-26"]
    assert "RO code does not start with the STATE code" in set(errors.PROBLEM)
    ml = repo.load_masterlist("Tamil Nadu", "2025-26")
    assert list(ml.columns[-2:]) == ["VILL_NM", "VILL_LGD"]
    ml.loc[0, ["VILL_NM", "VILL_LGD"]] = ["KANCHIPADI", "123456"]                  # as Module 2 fills them
    repo.save(ml, paths.masterlist_file("Tamil Nadu", "2025-26"))
    _import(sandbox, {"S": [ml_row(), ml_row(EXPT="2", EXPTID="133010114002")]})
    again = repo.load_masterlist("Tamil Nadu", "2025-26").set_index("UID")
    assert again.loc[ml.loc[0, "UID"], ["VILL_NM", "VILL_LGD"]].tolist() == ["KANCHIPADI", "123456"]
    errors = pd.read_csv(paths.ml_errors_file("Tamil Nadu"), dtype=str, keep_default_na=False)
    assert "RO code does not start with the STATE code" not in set(errors.PROBLEM)  # replaced by the new run
