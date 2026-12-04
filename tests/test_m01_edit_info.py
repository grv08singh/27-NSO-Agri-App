"""Module 1.2 Edit Districts and 1.3 Edit Crops (edit_info.py), and the module registry of Module 1."""
from datetime import datetime

import pandas as pd

from krishi_soft.core import lookups, paths
from krishi_soft.modules import registry
from krishi_soft.modules.m01_master_list import edit_info as ei
from krishi_soft.modules.m01_master_list.page_edit import CropsPage, DistrictsPage

DISTRICTS = ("STATE,STATE_SHORT,STATE_NM,STATE_HNM,RO,RO_NM,RO_HNM,SRO,SRO_NM,SRO_HNM,DIST,DIST_NM,DIST_HNM,"
             "DIST_LGD\n"
             "33,TN,Tamil Nadu,तमिलनाडु,332,CHENNAI,चेन्नई,3321,CHENNAI,चेन्नई,01,THIRUVALLUR,तिरुवल्लूर,602\n"
             "33,TN,Tamil Nadu,तमिलनाडु,332,CHENNAI,चेन्नई,3321,CHENNAI,चेन्नई,05,DHARMAPURI,धर्मपुरी,573\n"
             "33,TN,Tamil Nadu,तमिलनाडु,332,CHENNAI,चेन्नई,3321,CHENNAI,चेन्नई,30,KANYAKUMARI,कन्याकुमारी,\n"
             "01,JK,JAMMU & KASHMIR,जम्मू-कश्मीर,012,SRINAGAR,श्रीनगर,0122,BARAMULA,बारामूला,01,KUPWARA,कुपवाड़ा,8\n")
NOW = datetime(2026, 12, 2, 10, 30, 0)


def _districts(sandbox):
    f = sandbox / "artifacts" / "a00_common_db" / "district_info.csv"
    f.write_text(DISTRICTS, encoding="utf-8")
    return f


def test_module_1_is_on_the_home_page_not_in_the_workspace():
    assert registry.MODULES[0].key == "2"                       # the state workspace starts at Module 2 as before
    assert not any(m.key.split(".")[0] == "1" for m in registry.MODULES)
    import krishi_soft.ui.home as home
    assert (home.DistrictsPage, home.CropsPage) == (DistrictsPage, CropsPage)   # the Home boxes open 1.2 / 1.3
    assert (DistrictsPage.title, CropsPage.title) == ("Module 1.2 — Edit Districts", "Module 1.3 — Edit Crops")


def test_edit_district_row(sandbox):
    f = _districts(sandbox)
    rows = ei.district_rows("33")
    assert rows.DIST.tolist() == ["01", "05", "30"] and set(rows[ei.ROW]) == {"0", "1", "2"}
    r = rows.iloc[1].to_dict()
    assert ei.save_district(dict(r, RO_NM="MADRAS", DIST_NM=" Dharmapuri "), int(r[ei.ROW]), r, now=NOW) == []
    d = lookups.read_csv_str(f)
    assert list(d.columns) == lookups.DISTRICT_INFO_COLUMNS + ["TIMESTAMP"]
    assert d.iloc[1][["RO_NM", "DIST_NM", "TIMESTAMP"]].tolist() == ["MADRAS", "Dharmapuri", "2026-12-02 10:30:00"]
    assert d.TIMESTAMP.tolist().count("") == 3                        # only the saved row is stamped
    assert d.iloc[0].tolist()[:-1] == DISTRICTS.splitlines()[1].split(",")   # other rows untouched


def test_district_blank_and_duplicates_not_saved(sandbox):
    f = _districts(sandbox)
    before = f.read_text(encoding="utf-8")
    rows = ei.district_rows("33")
    kanya = rows.iloc[2].to_dict()
    assert ei.district_blanks(kanya) == ["DIST_LGD"]                  # Save stays disabled
    assert ei.save_district(kanya, 2, kanya) == ["DIST_LGD is blank"]
    assert "DIST_LGD 573 is already used" in ei.save_district(dict(kanya, DIST_LGD="573"), 2, kanya)[0]
    new = ei.new_district("33")
    assert new["STATE_NM"] == "Tamil Nadu" and new["DIST"] == "" and new["STATE_HNM"] == "तमिलनाडु"
    full = dict(new, RO="332", RO_NM="CHENNAI", RO_HNM="चेन्नई", SRO="3321", SRO_NM="CHENNAI", SRO_HNM="चेन्नई",
                DIST_NM="SALEM", DIST_HNM="सेलम")
    errs = ei.save_district(dict(full, DIST="5", DIST_LGD="8"), None)          # '5' = '05'; 8 is KUPWARA's
    assert any("STATE 33 + DIST 05 is already used" in e for e in errs)
    assert any("DIST_LGD 8 is already used" in e and "KUPWARA" in e for e in errs)   # the whole file is checked
    assert ei.save_district(dict(full, DIST="x7", DIST_LGD="590"), None) == ["DIST 'x7' is not a number"]
    assert f.read_text(encoding="utf-8") == before                    # nothing written
    assert ei.save_district(dict(full, DIST="7", DIST_LGD="590"), None, now=NOW) == []
    d = lookups.read_csv_str(f)
    assert d.iloc[-1][["STATE", "DIST", "DIST_NM", "DIST_LGD", "TIMESTAMP"]].tolist() == [
        "33", "07", "SALEM", "590", "2026-12-02 10:30:00"]
    assert ei.save_district(dict(kanya, DIST_LGD="603"), 2, kanya) == []      # a code typed for KANYAKUMARI


def test_district_row_moved_since_shown(sandbox):
    f = _districts(sandbox)
    r = ei.district_rows("33").iloc[1].to_dict()
    lines = f.read_text(encoding="utf-8").splitlines()
    f.write_text("\n".join([lines[0], lines[2], lines[1]] + lines[3:]) + "\n", encoding="utf-8")   # rows swapped
    assert "press Submit again" in ei.save_district(dict(r, RO_NM="X"), 1, r)[0]


def test_edit_crop_rows(sandbox):
    f = sandbox / "artifacts" / "a00_common_db" / "crop_info.csv"
    rows = ei.crop_rows("33")
    assert rows.CROPCODE.tolist() == ["0311", "1211", "1211", "1400"]           # SEASON 1, by CROPCODE
    assert "DRIAGE_RATIO" in rows.columns and "TIMESTAMP" in rows.columns
    jowar = rows[rows.CROPNAME == "JOWAR_UI"].iloc[0].to_dict()
    assert ei.crop_blanks(dict(jowar, CROPCODE=" ")) == ["CROPCODE"]
    assert ei.save_crop(dict(jowar, MAX_WEIGHT="abc"), int(jowar[ei.ROW]), jowar) == ["MAX_WEIGHT 'abc' is not a number"]
    assert ei.save_crop(dict(jowar, MAX_WEIGHT="2500", DRIAGE_RATIO="0.9"), int(jowar[ei.ROW]), jowar, now=NOW) == []
    c = lookups.read_csv_str(f)
    row = c[c.CROPNAME == "JOWAR_UI"].iloc[0]
    assert (row.MAX_WEIGHT, row.DRIAGE_RATIO, row.TIMESTAMP) == ("2500", "0.9", "2026-12-02 10:30:00")
    # the same STATE + SEASON + CROPCODE + CROPNAME + CROP_CD + CROP_NM as another row (codes '01' = '1', '311' =
    # '0311', names ignoring case) is not saved
    new = dict(ei.new_crop("33"), SEASON="01", CROPCODE="1400", CROPNAME="sugarcane", CROP_CD="14", CROP_NM="Sugarcane")
    assert "is already used" in ei.save_crop(new, None)[0]
    assert ei.save_crop(dict(new, SEASON="4", CROPCODE="811", CROPNAME="WHEAT", CROP_CD="08", CROP_NM="WHEAT"),
                        None, now=NOW) == []
    c = lookups.read_csv_str(f)
    assert c.iloc[-1][["STATE", "SEASON", "CROPCODE", "CROPNAME", "TIMESTAMP"]].tolist() == [
        "33", "4", "0811", "WHEAT", "2026-12-02 10:30:00"]
    assert lookups.load_crop_info().max_weight(("33", "1", "0311")) == 2500    # the app reads the edit


def test_state_choices(sandbox):
    _districts(sandbox)
    assert [c for c, _n in ei.state_choices()] == ["01", "33"]


def test_make_district_info_keeps_rows_saved_on_screen(sandbox, tmp_path):
    from conftest import ml_row, write_excel
    _districts(sandbox)
    r = ei.district_rows("33").iloc[0].to_dict()
    assert ei.save_district(dict(r, DIST_NM="TIRUVALLUR (EDITED)", DIST_LGD="602"), 0, r, now=NOW) == []
    write_excel(sandbox / "Import_MasterList" / "ML_TN_2025-26.xlsx",
                {"S": [ml_row(), ml_row(DISTRICT="05", DISTRICTNAME="DHARMAPURI", EXPTID="133050114001")]})
    src = tmp_path / "lgd.xlsx"
    pd.DataFrame({"STATE": ["33", "33"], "DISTRICT": ["1", "5"], "DISTRICT_LGD": ["999", "573"]}).to_excel(
        src, sheet_name="Final", index=False)
    import tools.make_district_info as tool
    res = tool.build(lgd_source=src, log=lambda _m: None)
    assert res["edited_kept"] == [("33", "01")] and res["edited"] == [("33", "01")]
    d = lookups.read_csv_str(paths.district_info_file())
    first = d[(d.STATE == "33") & (d.DIST == "01")].iloc[0]
    assert (first.DIST_NM, first.DIST_LGD, first.TIMESTAMP) == ("TIRUVALLUR (EDITED)", "602", "2026-12-02 10:30:00")


def test_crops_by_season(sandbox):
    """1.3 shows one state and one season (owner, 2026-12-03, F46): seasons of crop_info.csv and the Master Lists."""
    assert ei.season_choices("33") == [("1", "")]                       # no Master List yet: code only
    (sandbox / "artifacts" / "a00_common_db" / "state_info.csv").write_text(
        "STATE,STATENAME,SHORTSTATE,HOME_ORDER\n33,Tamil Nadu,TN,22\n", encoding="utf-8")   # code -> state folder
    ml = paths.masterlist_file("Tamil Nadu", "2025-26")
    ml.parent.mkdir(parents=True)
    ml.write_text("SEASONCODE,SEASONNAME\n01,KHARIF \n4,RABI\n", encoding="utf-8")
    assert ei.season_choices("33") == [("1", "KHARIF"), ("4", "RABI")]   # RABI: no crop yet, can get its first
    assert len(ei.crop_rows("33", "01")) == 4 and ei.crop_rows("33", "4").empty
    assert len(ei.crop_rows("33")) == 4                                 # None: every season
    assert ei.new_crop("33", "04")["SEASON"] == "4"


def test_delete_district_and_crop_rows(sandbox):
    """F47: several rows deleted at once; nothing deleted when a row moved since it was shown."""
    f = _districts(sandbox)
    rows = ei.district_rows("33")
    picked = [rows.iloc[0].to_dict(), rows.iloc[2].to_dict()]                 # THIRUVALLUR, KANYAKUMARI
    lines = f.read_text(encoding="utf-8").splitlines()
    f.write_text("\n".join([lines[0], lines[2], lines[1]] + lines[3:]) + "\n", encoding="utf-8")   # file changed
    assert "press Submit again" in ei.delete_districts(picked)[0]
    assert len(lookups.read_csv_str(f)) == 4                                   # nothing deleted
    rows = ei.district_rows("33")
    picked = [r for r in rows.to_dict("records") if r["DIST"] in ("01", "30")]
    assert ei.delete_districts(picked) == []
    d = lookups.read_csv_str(f)
    assert d.DIST_NM.tolist() == ["DHARMAPURI", "KUPWARA"]
    crops = ei.crop_rows("33", "1")
    assert ei.delete_crops([r for r in crops.to_dict("records") if r["CROPCODE"] == "1211"]) == []
    assert ei.crop_rows("33").CROPCODE.tolist() == ["0311", "1400"]


def test_delete_master_lists_and_home_counts(sandbox):
    from krishi_soft.core import repo
    from krishi_soft.modules.m01_master_list import service as m01
    (sandbox / "artifacts" / "a00_common_db" / "state_info.csv").write_text(
        "STATE,STATENAME,SHORTSTATE,HOME_ORDER\n33,Tamil Nadu,TN,22\n34,Puducherry,PY,23\n", encoding="utf-8")
    for state, n in (("Tamil Nadu", 3), ("Puducherry", 2)):
        repo.save(pd.DataFrame({"UID": [f"u{i}" for i in range(n)]}), paths.masterlist_file(state, "2025-26"))
    repo.save(pd.DataFrame({"UID": ["a"]}), paths.masterlist_file("Tamil Nadu", "2024-25"))
    assert m01.masterlist_counts("2025-26") == {"states": 2, "with_ml": 2, "experiments": 6}   # all years counted
    gone = m01.delete_master_lists(["Puducherry"], "2025-26")
    assert [p.name for p in gone] == ["ML_2025-26.csv"] and not paths.masterlist_file("Puducherry", "2025-26").parent.exists()
    assert repo.states_with_masterlist("2025-26") == ["Tamil Nadu"]
    assert m01.masterlist_counts("2025-26") == {"states": 2, "with_ml": 1, "experiments": 4}
    assert m01.delete_master_lists(["Puducherry"], "2025-26") == []           # nothing left to delete
