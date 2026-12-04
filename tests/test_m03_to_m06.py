"""Modules 3-5 and 6.1 (validation) on a small Master List + imported schedules written directly as CSVs."""
import zipfile
from datetime import date

import pandas as pd
import pytest

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.uid import cropcode_from_exptid, ml_uid, schedule_uid
from krishi_soft.modules.m03_control_register import service as m3
from krishi_soft.modules.m04_nr import service as m4
from krishi_soft.modules.m05_view_edit import service as m5
from krishi_soft.modules.m06_estimates import validation as m6
from krishi_soft.modules.m06_estimates.validation_rules import RuleContext, run_rules

from conftest import ml_row, rc7_row

ST, YR = "Tamil Nadu", "2025-26"


@pytest.fixture
def data(sandbox):
    lookups.ensure_states({"33": ("TAMIL NADU", "TN")})
    ml = pd.DataFrame([
        ml_row(),                                                        # received, harvested
        ml_row(EXPT="2", EXPTID="133010114002"),                         # received, rejected, missed
        ml_row(SELORDER="02", EXPTID="133010214001"),                    # not received
        ml_row(SAMPLE="2", EXPTID="233010114001"),                       # state sample, not received
    ])
    ml["UID"] = [ml_uid(r) for r in ml.to_dict("records")]
    repo.save(ml, paths.masterlist_file(ST, YR))
    rc7 = pd.DataFrame([rc7_row(), rc7_row(EXPTID="133010114002", EXPNO="2", STAGIN="2", REJ="1")])
    rc7["CROPCODE"] = rc7.EXPTID.map(cropcode_from_exptid)
    rc7["UID"] = [schedule_uid(r) for r in rc7.to_dict("records")]
    uids = dict(zip(rc7.EXPTID, rc7.UID))
    blocks = {
        "Sch20Block1": [{"EXPTID": "133010114001", "SURVVILL": "Kanchipadi"}],
        "Sch20Block5p1": [{"EXPTID": e, "WEIGHT": "360", "NETWEIGHT": "360000"} for e in uids],
        "Sch20Block9P1": [{"EXPTID": e, "SRL": s, "CROPCOND": "1", "AFF": "0"} for e in uids for s in ("1", "2")],
        "Sch20Block10": [{"EXPTID": "133010114001", "L1": "", "L2": ""}],          # missing for EXPT 2
    }
    repo.save(rc7, repo.schedule_table_file(ST, YR, "Sch20RC7"))
    for t, rows in blocks.items():
        df = pd.DataFrame(rows)
        df["UID"] = df.EXPTID.map(uids)
        repo.save(df, repo.schedule_table_file(ST, YR, t))
    return sandbox


def test_control_register(data):
    cr = m3.generate(ST, YR)
    central = cr.central("1")
    total = central[central.RONAME == "TOTAL"].iloc[0]
    assert (total.Plan, total.Received, total.Harvested, total.Missed, total.Rejected, total.NR) == (3, 2, 1, 1, 1, 1)
    assert cr.state("1").iloc[0][["Plan", "Received", "NR"]].tolist() == [1, 0, 1]
    assert paths.control_register_file(ST, YR).exists()


def test_control_register_per_season(data):
    ml = repo.load_masterlist(ST, YR)
    rabi = ml.iloc[[0]].assign(SEASONCODE="4", SEASONNAME="RABI", EXPTID="133010114009", SELORDER="09")
    rabi["UID"] = [ml_uid(r) for r in rabi.to_dict("records")]
    repo.save(pd.concat([ml, rabi], ignore_index=True), paths.masterlist_file(ST, YR))
    assert m3.seasons(ST, YR) == [("1", "KHARIF"), ("4", "RABI")]
    cr = m3.generate(ST, YR)
    plan = lambda season: cr.central(season).set_index("RONAME").at["TOTAL", "Plan"]
    assert (plan("1"), plan("01"), plan("4"), plan(None)) == (3, 3, 1, 4)
    assert cr.central("4").set_index("RONAME").at["TOTAL", "NR"] == 1
    assert cr.state("4").iloc[0]["Plan"] == 0


def test_crop_wise_control_register(data):
    ml = repo.load_masterlist(ST, YR)
    jowar = ml.iloc[[0]].assign(CROPCODE="0311", CROPNAME="JOWAR_UI", EXPTID="133010103111")
    jowar["UID"] = [ml_uid(r) for r in jowar.to_dict("records")]
    repo.save(pd.concat([ml, jowar], ignore_index=True), paths.masterlist_file(ST, YR))
    cr = m3.generate(ST, YR)
    c = cr.central_by_crop("1").set_index("CROPNAME")
    assert list(c.index) == ["JOWAR_UI", "SUGARCANE", "TOTAL"]          # sorted by crop code, TOTAL last
    assert (c.at["SUGARCANE", "Plan"], c.at["SUGARCANE", "Received"], c.at["JOWAR_UI", "NR"]) == (3, 2, 1)
    assert c.at["TOTAL", "Plan"] == 4 and c.at["JOWAR_UI", "CROPCODE"] == "0311"
    s = cr.state_by_crop("1").set_index("CROPNAME")
    assert s.at["SUGARCANE", "Plan"] == 1 and s.at["TOTAL", "NR"] == 1


def test_nr_lists(data):
    res = m4.generate(ST, YR, date(2026, 11, 28))
    assert res.central.to_dict("records") == [{"SEASONCODE": "1", "RONAME": "CHENNAI", "CROPCODE": "1400",
                                               "CROP_NM": "SUGARCANE", "DISTRICT": "01",
                                               "DISTRICTNAME": "THIRUVALLUR", "SELORDER": "02", "EXPT": "1"}]
    assert list(res.state.columns) == m4.STATE_COLUMNS and len(res.state) == 1
    assert res.state.iloc[0][["CROP_NM", "DISTRICTNAME"]].tolist() == ["SUGARCANE", "THIRUVALLUR"]
    saved = repo.load_cached(paths.central_nr_file(ST, YR, date(2026, 11, 28), None, "14_SUGARCANE"))
    assert list(saved.columns) == m4.CENTRAL_COLUMNS and saved.at[0, "CROP_NM"] == "SUGARCANE"
    assert sorted(p.name for p in res.saved) == ["Central_NR_14_SUGARCANE.csv", "State_NR_14_SUGARCANE.csv"]


def test_nr_per_season(data):
    ml = repo.load_masterlist(ST, YR)
    rabi = ml.iloc[[2]].assign(SEASONCODE="4", SEASONNAME="RABI", EXPTID="133010114009", SELORDER="09")
    rabi["UID"] = [ml_uid(r) for r in rabi.to_dict("records")]
    repo.save(pd.concat([ml, rabi], ignore_index=True), paths.masterlist_file(ST, YR))
    day = date(2026, 11, 28)
    assert len(m4.generate(ST, YR, day).central) == 2                         # all seasons
    kharif = m4.generate(ST, YR, day, season="01")                            # leading zero ignored
    assert kharif.central.SEASONCODE.tolist() == ["1"] and len(kharif.state) == 1
    assert kharif.folder == paths.nr_dir(ST, YR, day, "1") and kharif.folder.name == "Season_1"
    rabi_res = m4.generate(ST, YR, day, season="4")
    assert rabi_res.central.SELORDER.tolist() == ["09"] and rabi_res.state.empty
    assert paths.central_nr_file(ST, YR, day, None, "14_SUGARCANE").exists()    # all-season file kept
    assert [p.name for p in rabi_res.saved] == ["Central_NR_14.csv"]           # no State rows: no State file
    assert repo.load_cached(rabi_res.saved[0]).SELORDER.tolist() == ["09"]


def test_search_view_edit_export(data):
    found = m5.search(ST, YR, {"CROPCODE": "1400", "VILL": "1"})
    assert sorted(found.RECEIVED) == ["No", "Yes", "Yes"]          # SELORDER 01 rows; '1' matches '01'
    assert len(m5.search(ST, YR, {"ST": "2"})) == 1
    uid = "33_2026_1_1_1400_1_1_1"
    sched = m5.load_schedule(ST, YR, uid)
    edited = {t: df.copy() for t, df in sched.items()}
    edited["Sch20Block5p1"].at[0, "WEIGHT"] = "361"
    edited["Sch20Block9P1"].at[0, "AFF"] = "3,4"
    changes = {(c["TABLE"], c["FIELD"]): c["NEW"] for c in m5.save_edits(ST, YR, uid, edited)}
    assert changes[("Sch20Block5p1", "NETWEIGHT")] == "361000"
    assert changes[("Sch20RC7", "QTYG")] == "361" and changes[("Sch20RC7", "AFFECT")] == "3"
    assert repo.load_rc7(ST, YR).set_index("UID").at[uid, "QTYP"] == "361000"
    assert paths.edit_log_file(ST, YR).exists()
    doc = m5.export_docx(ST, YR, uid)
    assert doc == paths.schedule_docx_file(ST, YR, uid)
    xml = zipfile.ZipFile(doc).read("word/document.xml").decode("utf-8")
    assert "Kanchipadi" in xml


def test_validation(data):
    stale = paths.validation_failed_file(ST, YR)
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_text("old")
    res = m6.validate(ST, YR)
    assert (res.checked, res.passed) == (2, 1)
    assert set(res.failed.ERROR_FIELD) == {"Sch20Block10", "REJ"}
    assert list(res.failed.columns) == m6.FAILED_COLUMNS + ["UID"]               # UID kept for the screen only
    assert list(res.failed.columns[7:10]) == ["EXPNO", "CROPER", "ERROR_FIELD"] and set(res.failed.CROPER) == {"100"}
    assert list(repo.load_cached(stale).columns) == m6.FAILED_COLUMNS           # CSV without UID
    assert "old" not in stale.read_text(encoding="utf-8-sig")
    assert len(repo.load_rc7(ST, YR, stage="validated")) == 1


def test_ignore_errors_adds_schedule_to_validated(data):
    bad_uid = "33_2026_1_1_1400_1_1_2"                     # EXPT 2: REJ = 1 and Block 10 missing
    res = m6.ignore_errors(ST, YR, [bad_uid])
    assert (res.checked, res.passed, res.ignored, len(res.failed)) == (2, 2, 1, 0)
    assert set(repo.load_rc7(ST, YR, stage="validated").UID) == {"33_2026_1_1_1400_1_1_1", bad_uid}
    assert not paths.validation_failed_file(ST, YR).exists()
    ign = repo.load_cached(paths.ignored_errors_file(ST, YR))
    assert list(ign.columns) == m6.IGNORED_COLUMNS and set(ign.ERROR_FIELD) == {"Sch20Block10", "REJ"}
    assert m6.validate(ST, YR).passed == 2                  # ignore is remembered by later runs
    m6.ignore_errors(ST, YR, [bad_uid])                     # ignoring again adds no duplicate lines
    assert len(repo.load_cached(paths.ignored_errors_file(ST, YR))) == 2

    # a different error later (data changed) makes the schedule fail again, showing only the new error
    b9 = repo.load_table(ST, YR, "Sch20Block9P1")
    b9.loc[(b9.UID == bad_uid) & (b9.SRL == "1"), "CROPCOND"] = "3"       # below normal, AFF 0 -> new error
    repo.save(b9, repo.schedule_table_file(ST, YR, "Sch20Block9P1"))
    res = m6.validate(ST, YR)
    assert res.passed == 1 and res.failed.ERROR_FIELD.tolist() == ["CROPCOND/AFF"]


def test_rules():
    base = {"NETWEIGHT": "600000", "CROPCOND": "3", "AFF": "0", "REJ": "0", "_MISSING": [], "STAT": "33",
            "CROPCODE": "1400", "WEIGHT": "600", "QTYG": "600", "QTYP": "600000", "CROPCON": "3", "AFFECT": "0"}
    fields = [f for f, _ in run_rules(base, RuleContext(max_weight=500000))]
    assert "NETWEIGHT" in fields and "CROPCOND/AFF" in fields
    good = {**base, "NETWEIGHT": "1000", "QTYP": "1000", "WEIGHT": "1", "QTYG": "1", "CROPCOND": "1", "CROPCON": "1"}
    assert run_rules(good, RuleContext(max_weight=500000)) == []
    assert [f for f, _ in run_rules({**good, "AFF": "3,4", "AFFECT": "3"}, RuleContext(None))] == ["CROPCOND/AFF"]


def test_control_register_tables_saved_per_season(data):
    cr = m3.generate(ST, YR, "ro")
    assert [p.name for p in cr.saved] == ["KHARIF_Central_CR.csv", "KHARIF_State_CR.csv"]
    ro = repo.load_cached(cr.saved[0])
    assert list(ro.columns[:2]) == ["ROCODE", "RONAME"] and ro[ro.RONAME == "TOTAL"].Plan.tolist() == ["3"]
    assert repo.load_cached(cr.saved[1]).SAMPLE.tolist() == ["State"]
    cols = list(ro.columns)
    assert cols[cols.index("Harvested") + 1] == "Harvest%" and all(v == m3.harvest_pct(int(h), int(p))
                                                       for v, h, p in zip(ro["Harvest%"], ro.Harvested, ro.Plan))
    assert (m3.harvest_pct(2, 3), m3.harvest_pct(587, 640), m3.harvest_pct(0, 0)) == ("66.67", "91.72", "")
    crop = m3.generate(ST, YR, "crop", "01").saved                             # the season on screen only
    assert [p.name for p in crop] == ["KHARIF_Central_CropWise_CR.csv", "KHARIF_State_CropWise_CR.csv"]
    assert m3.generate(ST, YR, "crop", "4").saved == []                          # season not in the Master List
    assert list(repo.load_cached(crop[1]).columns[:2]) == ["CROPCODE", "CROPNAME"]
    assert crop[0].parent == paths.control_register_file(ST, YR).parent       # the "Open folder" folder
    saved = m3.load_saved(ST, YR, "ro", "KHARIF")       # still readable; the page no longer shows it on arrival (F47)
    assert list(saved) == ["Central", "State"] and saved["Central"].equals(ro)
    assert m3.load_saved(ST, YR, "ro", "RABI") is None and m3.saved_on(ST, YR, "crop", "KHARIF") is not None


def test_nr_for_chosen_crops(data):
    ml = repo.load_masterlist(ST, YR)
    jowar = ml.iloc[[2]].assign(CROPCODE="0311", CROPNAME="JOWAR_UI", CROP_CD="03", CROP_NM="JOWAR",
                                EXPTID="133010203111")
    jowar["UID"] = [ml_uid(r) for r in jowar.to_dict("records")]
    repo.save(pd.concat([ml.assign(CROP_CD="14", CROP_NM="SUGARCANE"), jowar], ignore_index=True),
              paths.masterlist_file(ST, YR))
    assert m4.crop_options(ST, YR, "1") == [("03", "JOWAR"), ("14", "SUGARCANE")]
    day = date(2026, 1, 5)
    every = m4.generate(ST, YR, day, season="1")
    only = m4.generate(ST, YR, day, season="1", crops=["03"])
    assert len(every.central) == 2 and only.central.CROPCODE.tolist() == ["0311"]
    # one file per crop and sample, whatever was chosen; lists without rows are not saved
    assert sorted(p.name for p in every.saved) == ["Central_NR_03_JOWAR.csv", "Central_NR_14_SUGARCANE.csv",
                                                   "State_NR_14_SUGARCANE.csv"]
    assert [p.name for p in only.saved] == ["Central_NR_03_JOWAR.csv"]
    assert not paths.state_nr_file(ST, YR, day, "1", "03_JOWAR").exists()


def test_validation_of_a_selection_keeps_the_rest(data):
    full = m6.validate(ST, YR)
    assert (full.checked, full.passed) == (2, 1)
    opts = m6.options(ST, YR)
    assert opts["seasons"] == [("1", "KHARIF")] and opts["samples"] == ["1", "2"]
    assert opts["crops"]["1"][0][0] == "14"
    with pytest.raises(ValueError):                                   # nothing of that crop imported
        m6.validate(ST, YR, m6.Selection("1", "1", ("03",)))
    with pytest.raises(ValueError):
        m6.validate(ST, YR, m6.Selection("1", "2"))
    # the selection is re-checked after its data changed; nothing else is touched
    res = m6.validate(ST, YR, m6.Selection("1", "1", ("14",)))
    assert (res.checked, res.passed) == (2, 1)
    assert len(repo.load_rc7(ST, YR, stage="validated")) == 1
    assert len(repo.load_cached(paths.validation_failed_file(ST, YR))) == len(full.failed)


def test_validation_of_a_selection_leaves_other_seasons(data):
    m6.validate(ST, YR)
    vfile = repo.schedule_table_file(ST, YR, "Sch20RC7", stage="validated")
    other = rc7_row(EXPTID="133010114009", SESON="4").copy()
    other.update(UID="33_2026_4_1_1400_1_9_1", CROPCODE="1400")
    repo.save(pd.concat([repo.load_cached(vfile), pd.DataFrame([other])], ignore_index=True), vfile)
    ffile = paths.validation_failed_file(ST, YR)
    failed = repo.load_cached(ffile)
    extra = failed.iloc[[0]].assign(SESON="4", EXPTID="133010114008")
    repo.save(pd.concat([failed, extra], ignore_index=True), ffile)
    m6.validate(ST, YR, m6.Selection("1", "1"))
    assert "33_2026_4_1_1400_1_9_1" in set(repo.load_cached(vfile).UID)          # season 4: still validated
    after = repo.load_cached(ffile)
    assert "133010114008" in set(after.EXPTID) and len(after) == len(failed) + 1   # its failure still listed
    m6.validate(ST, YR)                                                            # a full run starts again
    assert "33_2026_4_1_1400_1_9_1" not in set(repo.load_cached(vfile).UID)


def test_validated_crop_hidden_until_its_inputs_change(data):
    """F47: a crop whose schedules all passed for a season + sample is not offered again until an input changes."""
    sel = m6.Selection("1", "1", ("14",))
    m6.validate(ST, YR, sel)                                       # EXPT 2 fails: the crop is not done
    assert m6.validated_crops(ST, YR, "1", "1") == set()
    m6.ignore_errors(ST, YR, ["33_2026_1_1_1400_1_1_2"], sel)      # now every schedule of the crop passes
    assert m6.validated_crops(ST, YR, "1", "1") == {"14"}
    assert m6.validated_crops(ST, YR, "1", "2") == set()           # another sample
    b1 = repo.load_table(ST, YR, "Sch20Block1")
    b1.loc[0, "SURVVILL"] = "Kanchipuram"                          # an input value changes (a new import, Module 5)
    repo.save(b1, repo.schedule_table_file(ST, YR, "Sch20Block1"))
    assert m6.validated_crops(ST, YR, "1", "1") == set()           # offered again
    m6.validate(ST, YR, sel)
    assert m6.validated_crops(ST, YR, "1", "1") == {"14"}
    rc7 = repo.load_rc7(ST, YR)
    repo.save(rc7.assign(TIMESTAMP="2026-12-31 10:00:00"), repo.schedule_table_file(ST, YR, "Sch20RC7"))
    assert m6.validated_crops(ST, YR, "1", "1") == {"14"}           # re-imported with the same values: still done
