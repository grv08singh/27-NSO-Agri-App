"""Sub-module 8.1 — RC7 Preparation: the cleaning port and NEXP / NEXNR / CONFAC."""
import pandas as pd
import pytest

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.uid import cropcode_from_exptid, ml_uid, schedule_uid
from krishi_soft.modules.m07_estimates import store
from krishi_soft.modules.m08_status_report import rc7 as m8
from krishi_soft.modules.m08_status_report.rc7_cleaning import clean_rc7

from conftest import ml_row, rc7_row

ST, YR = "Tamil Nadu", "2025-26"


def _frame(rows):
    return pd.DataFrame(rows).fillna("")


def test_cleaning_rules_as_in_the_script():
    rows = _frame([
        rc7_row(EXPTID="033010114001", CROP="14", STAGIN="1", REJ="1", E14="2", QTN="40", CODN="", QTP="", CODP="9",
                QTK="", CODK="8", NIRR=""),                                   # harvested
        rc7_row(EXPTID="033010155001", EXPNO="2", CROP="55", STAGIN="2", QTYG="360", E13="1"),     # missed
        rc7_row(EXPTID="033010103001", EXPNO="3", CROP="03", STAGIN="3", CCE="7", QTYG="5"),       # lost
        rc7_row(EXPTID="033010103002", EXPNO="4", CROP="03", ST="2"),                               # other sample
        rc7_row(EXPTID="033010103003", EXPNO="5", CROP="03", STAT="34"),                            # other state
    ])
    out = clean_rc7(rows, 33, 1, 1, 2026).set_index("EXPNO")
    assert list(out.index) == [1, 2, 3]                          # state, season and sample of the call only
    assert out["EXPTID"].tolist() == ["033010114001", "033010155001", "033010103001"]   # text: leading zero kept
    assert (out["YR"] == 2026).all()
    assert out.loc[2, "CROP"] == 12                              # cotton B 55 -> 12
    assert out["REJ"].tolist() == [0, 0, 0]                      # the script's two where() leave REJ 0 always
    h = out.loc[1]
    assert h["E14"] == 8                                         # sugarcane
    assert (h["CODN"], h["QTN"], h["CODP"], h["QTP"], h["FERTC"]) == (1, 40, 9, 0, 1)
    assert pd.isna(h["QTK"]) and h["NIRR"] == 0 and h["IRR"] == 0
    assert pd.isna(out.loc[2, "QTYG"]) and out.loc[2, "REXML"] == 9 and pd.isna(out.loc[2, "E13"])
    lost = out.loc[3]
    assert pd.isna(lost["CCE"]) and pd.isna(lost["QTYG"]) and pd.isna(lost["AFFECT"])


@pytest.fixture
def data(sandbox):
    lookups.ensure_states({"33": ("TAMIL NADU", "TN")})
    plan = [("1", "1400", 3), ("1", "1211", 1), ("1", "5511", 2), ("1", "0311", 2), ("2", "1400", 1)]
    ml = []
    for sample, code, n in plan:
        for i in range(n):
            ml.append(ml_row(SAMPLE=sample, CROPCODE=code, EXPT=str(i + 1), CROP_CD=code[:2],
                             CROP_NM={"14": "SUGARCANE", "12": "COTTON_A", "55": "COTTON_B", "03": "JOWAR"}[code[:2]],
                             EXPTID=f"{sample}3301{code}{i + 1:03d}"[:12]))
    ml.append(ml_row(SEASONCODE="4", SEASONNAME="RABI", CROPCODE="0411", CROP_CD="04", EXPTID="433010104001"))
    ml = pd.DataFrame(ml)
    ml["UID"] = [ml_uid(r) for r in ml.to_dict("records")]
    repo.save(ml, paths.masterlist_file(ST, YR))
    rc7 = _frame([
        rc7_row(EXPTID="133010114001", CROP="14", EXPNO="1"),
        rc7_row(EXPTID="133010114002", CROP="14", EXPNO="2"),
        rc7_row(EXPTID="133010155001", CROP="55", EXPNO="1"),
        rc7_row(EXPTID="133010103001", CROP="03", EXPNO="1"),
        rc7_row(EXPTID="233010114001", CROP="14", ST="2"),
        rc7_row(EXPTID="433010104001", CROP="04", SESON="4"),
    ])
    rc7["CROPCODE"] = rc7.EXPTID.map(cropcode_from_exptid)
    rc7["UID"] = [schedule_uid(r) for r in rc7.to_dict("records")]
    repo.save(rc7, repo.schedule_table_file(ST, YR, repo.RC7))
    est = dict(STATE="33", YEAR=YR, SEASON="1", SEASONNAME="KHARIF", STATENAME=ST)
    store.save_estimate_row(ST, YR, "KHARIF", {**est, "CROP_CD": "14", "SAMPLES": "1", "CROPCODES": "1400",
                                               "CROP_NM": "SUGARCANE", "DRIAGE_RATIO": "0.5",
                                               "CONVERSION_FACTOR": "1", "RECOVERY_RATIO": "0.1"})
    store.save_estimate_row(ST, YR, "KHARIF", {**est, "CROP_CD": "12", "SAMPLES": "4",
                                               "CROPCODES": "1211,1212,5511,5512", "CROP_NM": "COTTON",
                                               "GINNING_RATIO": "0.33"})
    return sandbox


def test_generate_counts_confac_and_files(data):
    res = m8.generate(ST, YR, "1")
    assert res.saved == paths.status_report_dir(ST, YR, "KHARIF") / "RC7.csv"
    saved = repo.load_cached(paths.rc7_file(ST, YR, "KHARIF"))
    assert saved["ST"].tolist() == ["1", "1", "1", "1", "2"]               # Central rows, then State rows
    assert not {"UID", "CROPCODE", "EXPTID", "SRL"} & set(saved.columns)
    assert saved.columns[0] == "RC" and not {"EXPTID", "SRL"} & set(res.tables["Central"].columns)  # nor on screen
    by = saved.set_index(["ST", "CROP", "EXPNO"])
    assert by.loc[("1", "14", "1"), ["NEXP", "NEXNR", "CONFAC", "YR"]].tolist() == ["3", "1", "500", "2025"]
    cotton = by.loc[("1", "12", "1")]                     # 55 counted with 12 (1 + 2 planned, 1 received)
    assert cotton[["NEXP", "NEXNR", "CONFAC"]].tolist() == ["3", "2", "3300"]
    assert by.loc[("1", "3", "1"), ["NEXP", "NEXNR", "CONFAC"]].tolist() == ["2", "1", ""]   # no JOWAR estimate
    back = m8.load_saved(ST, YR, "1")                     # the page shows the saved file on arrival
    assert back.loaded and back.saved == res.saved and list(back.tables) == ["Central", "State"]
    assert back.tables["Central"].equals(saved[saved["ST"] == "1"].reset_index(drop=True))
    b = back.summary.set_index(["SAMPLE", "CROP"])
    assert b.loc[("Central", "12"), ["CROP_NM", "NEXP", "RECEIVED", "NEXNR", "CONFAC"]].tolist() == [
        "COTTON_A", "3", 1, "2", "3300"]
    assert m8.load_saved(ST, YR, "4") is None             # RABI not generated yet
    state = res.tables["State"]
    assert state[["NEXP", "NEXNR", "CONFAC"]].iloc[0].tolist() == ["1", "0", ""]          # estimate is sample 1
    s = res.summary.set_index(["SAMPLE", "CROP"])
    assert s.loc[("Central", "12"), ["NEXP", "RECEIVED", "NEXNR"]].tolist() == [3, 1, 2]
    assert any("03" in w for w in res.warnings) and any("State" in w and "14" in w for w in res.warnings)


def test_generate_errors_and_other_season(data):
    res = m8.generate(ST, YR, "4")                        # no estimates for RABI: CONFAC blank, one warning
    assert res.saved.parent.name == "RABI" and res.saved.name == "RC7.csv" and list(res.tables) == ["Central"]
    assert res.tables["Central"]["CONFAC"].tolist() == [""]
    assert res.warnings == ["No estimates saved for RABI (Module 7.1) — CONFAC is blank."]
    with pytest.raises(m8.RC7Error):
        m8.generate(ST, YR, "9")


def test_find_estimate_prefers_code_and_sample():
    est = m8._estimates(pd.DataFrame([
        {"SEASON": "1", "CROP_CD": "03", "SAMPLES": "1,2", "CROPCODES": "0311,0312", "CROP_NM": "JOWAR",
         "DRIAGE_RATIO": "0.8", "UPDATED_ON": "2026-11-29"},
        {"SEASON": "1", "CROP_CD": "03", "SAMPLES": "1", "CROPCODES": "0311", "CROP_NM": "JOWAR",
         "DRIAGE_RATIO": "0.9", "UPDATED_ON": "2026-11-28"},
    ]), "1")
    assert m8.find_estimate(est, "1", "0311", "3").confac == 9000         # code + one sample beats pooled
    assert m8.find_estimate(est, "2", "0311", "3").confac == 8000
    assert m8.find_estimate(est, "1", "0312", "3").confac == 8000         # the estimate listing the code
    assert m8.find_estimate(est, "1", "0411", "4") is None
