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
    assert list(added.columns) == lookups.DISTRICT_INFO_COLUMNS
    assert added[["STATE", "STATE_SHORT", "STATE_NM", "RO", "RO_NM", "DIST", "DIST_NM"]].values.tolist() == [
        ["33", "TN", "Tamil Nadu", "332", "CHENNAI", "01", "THIRUVALLUR"],
        ["33", "TN", "Tamil Nadu", "332", "CHENNAI", "05", "DHARMAPURI"]]
    assert added.DIST_HNM.iloc[0] == "तिरुवल्लूर"
    assert any("STATE 33, DIST 05: DIST_NM differs" in i["ERROR"] and "DHARMAPURAM" in i["ERROR"]
               for i in rep.issues)                                                # spelling variants warned
    f.write_text(f.read_text(encoding="utf-8-sig").replace("THIRUVALLUR", "TIRUVALLUR"), encoding="utf-8")
    rep2 = _import(sandbox, {"S": rows + [ml_row(DISTRICT="07", DISTRICTNAME="SALEM", EXPTID="133070114001")]})
    assert rep2.summary["district_info.csv — added"].DIST.tolist() == ["07"]       # only the new one
    text = f.read_text(encoding="utf-8-sig")
    assert "TIRUVALLUR" in text and "THIRUVALLUR" not in text                      # owner's edit kept


def test_dist_lgd_from_district_info(sandbox, tmp_path):
    rows = [ml_row(), ml_row(DISTRICT="05", DISTRICTNAME="DHARMAPURI", EXPTID="133050114001")]
    rep = _import(sandbox, {"S": rows})                      # district_info.csv built, no codes yet
    assert set(repo.load_masterlist("Tamil Nadu", "2025-26").DIST_LGD) == {""}
    assert any("no DIST_LGD" in i["ERROR"] and "01, 05" in i["ERROR"] for i in rep.issues)
    src = tmp_path / "lgd.xlsx"                              # the owner's mapping (sheet Final), key repeated
    pd.DataFrame({"STATE": ["33", "33", "33", "1"], "DISTRICT": ["1", "1", "5", "1"],
                  "DISTRICTNAME": ["Thiruvallur", "Tiruvallur", "Dharmapuri", "Kupwara"],
                  "DISTRICT_LGD": ["602", "602", "573", "8"]}).to_excel(src, sheet_name="Final", index=False)
    import tools.add_district_lgd as tool
    res = tool.build(src)
    assert sorted(res["filled"]) == [("33", "01"), ("33", "05")] and res["not_in_file"] == [("01", "01")]
    assert res["conflicts"] == [] and lookups.district_lgd() == {("33", "01"): "602", ("33", "05"): "573"}
    info = lookups.read_csv_str(paths.district_info_file())
    assert list(info.columns[-1:]) == ["DIST_LGD"] and info.DIST_LGD.tolist() == ["602", "573"]
    rep = _import(sandbox, {"S": rows + [ml_row(DISTRICT="07", DISTRICTNAME="SALEM", EXPTID="133070114001")]})
    ml = repo.load_masterlist("Tamil Nadu", "2025-26")
    assert dict(zip(ml.DISTRICT, ml.DIST_LGD)) == {"01": "602", "05": "573", "07": ""}     # 07: new, no code
    assert list(ml.columns[-3:]) == ["DIST_LGD", "VILL_LGD", "VILL_NM"]
    assert lookups.district_lgd()[("33", "05")] == "573"     # the new row did not touch the codes
    assert any("no DIST_LGD" in i["ERROR"] and "07" in i["ERROR"] for i in rep.issues)


def test_make_district_info_from_master_lists(sandbox, tmp_path):
    f = sandbox / "artifacts" / "a00_common_db" / "district_info.csv"
    earlier = ("STATE,STATENAME,DISTRICT,DISTRICTNAME,HDISTRICTNAME,DIST_LGD\n"
               "33,Tamil Nadu,01,OLD NAME,,\n33,Tamil Nadu,30,KANYAKUMARI,,999\n")
    f.write_text(earlier, encoding="utf-8")
    (sandbox / "Import_MasterList" / "TN").mkdir()
    rep = _import(sandbox, {"S": [ml_row()]}, name="TN/ML_TN_2025-26.xlsx")   # earlier layout: not touched
    assert any("earlier layout" in i["ERROR"] and i["LEVEL"] == "ERROR" for i in rep.issues)
    assert f.read_text(encoding="utf-8") == earlier
    sro = dict(SROCODE="3321", SRONAME="CHENNAI SRO", HSTATENAME="तमिलनाडु")
    (sandbox / "Import_MasterList" / "TN").mkdir(exist_ok=True)
    write_excel(sandbox / "Import_MasterList" / "TN" / "ML_TN2_2025-26.xlsx", {"S": [
        ml_row(**sro), ml_row(EXPT="2", EXPTID="133010114002", **sro),
        ml_row(DISTRICT="05", DISTRICTNAME="DHARMAPURI", RONAME="MADRAS", EXPTID="133050114001", **sro),
        ml_row(STATE="", DISTRICT="07", DISTRICTNAME="SALEM", EXPTID="133070114001", **sro)]})  # STATE from EXPTID
    src = tmp_path / "lgd.xlsx"
    pd.DataFrame({"STATE": ["33", "33"], "DISTRICT": ["1", "5"], "DISTRICT_LGD": ["602", "573"]}).to_excel(
        src, sheet_name="Final", index=False)
    import tools.make_district_info as tool
    res = tool.build(lgd_source=src, log=lambda _m: None)
    assert len(res["files"]) == 2 and any("_Processed" in str(p) for p in res["files"])   # processed files read
    d = lookups.read_csv_str(f)
    assert list(d.columns) == lookups.DISTRICT_INFO_COLUMNS + ["TIMESTAMP"]
    assert d[["DIST", "DIST_NM", "RO_NM", "SRO", "SRO_NM", "DIST_LGD"]].values.tolist() == [
        ["01", "THIRUVALLUR", "CHENNAI", "3321", "CHENNAI SRO", "602"],
        ["05", "DHARMAPURI", "CHENNAI", "3321", "CHENNAI SRO", "573"],   # RO 332's most used name
        ["07", "SALEM", "CHENNAI", "3321", "CHENNAI SRO", ""],
        ["30", "KANYAKUMARI", "", "", "", "999"]]                  # in no Master List: kept, typed code kept
    assert set(d.STATE_NM) == {"Tamil Nadu"} and set(d.STATE_HNM) == {"तमिलनाडु", ""}
    assert res["kept"] == [("33", "30")]
    assert [(c["LEVEL"], c["COLUMN"], c["USED"], c["ALSO"]) for c in res["spellings"]] == [
        ("RO 332", "RO_NM", "CHENNAI", "MADRAS")]
    rep = _import(sandbox, {"S": [ml_row()]})                  # the new layout is used by Module 1
    assert not any("earlier layout" in i["ERROR"] for i in rep.issues)
    ml = repo.load_masterlist("Tamil Nadu", "2025-26")         # (ML_TN2 was waiting too: imported as well)
    assert dict(zip(ml.DISTRICT, ml.DIST_LGD)) == {"01": "602", "07": ""}   # 05: RONAME MADRAS, not imported
    assert any("RONAME 'MADRAS' does not match" in i["ERROR"] for i in rep.issues)


def test_name_key():
    from krishi_soft.core.codes import name_key
    assert name_key(" Uttar  pradesh ") == name_key("UTTARPRADESH")
    assert name_key("हनुमानगढ़") == name_key("हनुमानगढ़")          # nukta letter / letter + nukta
    assert name_key("राजस्‍थान") == name_key("राजस्थान")         # zero-width joiner
    assert name_key("AYODHYA") != name_key("FAIZABAD")


DISTRICT_INFO = ("STATE,STATE_SHORT,STATE_NM,STATE_HNM,RO,RO_NM,RO_HNM,SRO,SRO_NM,SRO_HNM,DIST,DIST_NM,DIST_HNM,"
                 "DIST_LGD\n"
                 "33,TN,Tamil Nadu,,332,CHENNAI,,3321,CHENNAI SRO,,01,THIRUVALLUR,,602\n"
                 "33,TN,Tamil Nadu,,332,CHENNAI,,3321,CHENNAI SRO,,05,DHARMAPURI,,573\n"
                 "33,TN,Tamil Nadu,,332,CHENNAI,,3321,CHENNAI SRO,,07,SALEM,,\n")


def test_district_columns_must_match_district_info(sandbox):
    (sandbox / "artifacts" / "a00_common_db" / "district_info.csv").write_text(DISTRICT_INFO, encoding="utf-8")
    d05 = dict(DISTRICT="05", DISTRICTNAME="DHARMAPURI")
    rows = [ml_row(STATENAME="TAMIL NADU", DISTRICTNAME="Thiruvallur "),                 # case / spaces: same
            ml_row(SELORDER="02", RONAME="MADRAS", EXPTID="133010214001"),              # RONAME differs
            ml_row(SELORDER="03", SROCODE="3322", EXPTID="133010314001"),              # SROCODE differs
            ml_row(SELORDER="04", SROCODE="3321", EXPTID="133010414001"),              # same
            ml_row(DIST_LGD="573", **d05, EXPTID="133050114001"),                       # own code = district_info's
            ml_row(DIST_LGD="602", SELORDER="02", **d05, EXPTID="133050214001"),        # code of district 01
            ml_row(DIST_LGD="574", SELORDER="03", **d05, EXPTID="133050314001"),        # other code than 05's
            ml_row(DIST_LGD="999", DISTRICT="07", DISTRICTNAME="SALEM", EXPTID="133070114001")]  # 07 has no code
    rep = _import(sandbox, {"S": rows})
    ml = repo.load_masterlist("Tamil Nadu", "2025-26")
    assert sorted(zip(ml.DISTRICT, ml.SELORDER, ml.DIST_LGD)) == [
        ("01", "01", "602"), ("01", "04", "602"), ("05", "01", "573"), ("07", "01", "999")]
    assert any("4 row(s) not imported: district columns differ" in m for m in rep.messages)
    err = pd.read_csv(paths.ml_errors_file("Tamil Nadu"), dtype=str, keep_default_na=False)
    mine = err[err.PROBLEM.str.contains("does not match district_info.csv")]
    assert sorted(zip(mine.ROW, mine.COLUMN, mine.VALUE)) == [
        ("3", "RONAME", "MADRAS"), ("4", "SROCODE", "3322"),
        ("7", "DISTRICT", "05"), ("7", "DISTRICTNAME", "DHARMAPURI"),             # found by DIST_LGD 602
        ("8", "DIST_LGD", "574")]
    assert set(mine.STATE) == {"33"} and set(mine.YEAR) == {"2025-26"}
    assert mine[mine.COLUMN == "RONAME"].PROBLEM.iloc[0] == (
        "RONAME 'MADRAS' does not match district_info.csv ('CHENNAI' for STATE 33 DISTRICT 01) — row not imported")
    assert (sandbox / "artifacts" / "a00_common_db" / "district_info.csv").read_text(encoding="utf-8") == DISTRICT_INFO


def test_reference_files_have_one_row_per_key(sandbox):
    common = sandbox / "artifacts" / "a00_common_db"
    lines = ["STATE,STATE_NM,DIST,DIST_NM,DIST_HNM",
             "33,Tamil Nadu,01,TIRUVALLUR,",
             "33,Tamil Nadu,1,THIRUVALLUR,",          # same key as above ('1' = '01')
             "33,Tamil Nadu,01,TIRUVALLUR,"]          # exact repeat
    (common / "district_info.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rep = _import(sandbox, {"S": [ml_row(), ml_row(EXPT="2", EXPTID="133010114002")]})
    d = lookups.read_csv_str(common / "district_info.csv")
    assert d[["DIST", "DIST_NM"]].values.tolist() == [["01", "TIRUVALLUR"]]   # first kept, 2 removed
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
    assert list(ml.columns[-3:]) == ["DIST_LGD", "VILL_LGD", "VILL_NM"]
    ml.loc[0, ["VILL_NM", "VILL_LGD"]] = ["KANCHIPADI", "123456"]                  # as Module 2 fills them
    repo.save(ml, paths.masterlist_file("Tamil Nadu", "2025-26"))
    _import(sandbox, {"S": [ml_row(), ml_row(EXPT="2", EXPTID="133010114002")]})
    again = repo.load_masterlist("Tamil Nadu", "2025-26").set_index("UID")
    assert again.loc[ml.loc[0, "UID"], ["VILL_NM", "VILL_LGD"]].tolist() == ["KANCHIPADI", "123456"]
    errors = pd.read_csv(paths.ml_errors_file("Tamil Nadu"), dtype=str, keep_default_na=False)
    assert "RO code does not start with the STATE code" not in set(errors.PROBLEM)  # replaced by the new run
