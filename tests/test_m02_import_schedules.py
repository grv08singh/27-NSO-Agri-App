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


def test_village_name_and_lgd_filled_in_the_master_list(sandbox):
    import pandas as pd
    from krishi_soft.core import lookups, paths, repo
    from krishi_soft.core.uid import ml_uid
    from krishi_soft.modules.m02_import_schedules import service
    from conftest import ml_row
    lookups.ensure_states({"33": ("TAMIL NADU", "TN")})
    ml = pd.DataFrame([ml_row(), ml_row(SELORDER="02", EXPTID="133010214001"),
                       ml_row(SELORDER="03", EXPTID="133010314001")]).assign(VILL_NM="", VILL_LGD="")
    ml["UID"] = [ml_uid(r) for r in ml.to_dict("records")]
    repo.save(ml, paths.masterlist_file("Tamil Nadu", "2025-26"))
    b1 = pd.DataFrame({"UID": ml.UID[:2], "SURVVILL": ["Kanchipadi", "Old Town"], "ORGVILL": ["", "Puthur"]})
    repo.save(b1, repo.schedule_table_file("Tamil Nadu", "2025-26", "Sch20Block1"))
    lgd = pd.DataFrame({"STATE": ["33", "33", "33", "33"], "DISTRICT": ["01", "01", "01", "02"],
                        "SUBDISTRICT": ["", "", "", ""], "VILL_NM": ["KANCHIPADI", "PUTHUR", "PUTHUR", "KANCHIPADI"],
                        "VILL_LGD": ["111", "222", "333", "444"]})
    paths.lgd_villages_file().parent.mkdir(parents=True, exist_ok=True)
    lgd.to_csv(paths.lgd_villages_file(), index=False, encoding="utf-8-sig", compression="gzip")
    out = service.fill_villages("Tamil Nadu", "2025-26")
    assert (out["VILL_NM"], out["VILL_LGD"]) == (2, 1)
    got = repo.load_masterlist("Tamil Nadu", "2025-26")
    assert got.VILL_NM.tolist() == ["Kanchipadi", "Puthur", ""]          # substituted plot: the original village
    assert got.VILL_LGD.tolist() == ["111", "", ""]                      # PUTHUR twice in the district: left blank


def test_imported_schedules_shown_on_arrival(sandbox):
    """F47: Module 2 shows the schedules imported before for the State + Year, newest import first."""
    import pandas as pd
    from krishi_soft.core import repo
    from krishi_soft.modules.m02_import_schedules import service
    assert service.imported_schedules("Tamil Nadu", "2025-26").empty
    repo.save(pd.DataFrame({"UID": ["a", "b"], "TIMESTAMP": ["2026-11-01 10:00:00", "2026-12-01 09:00:00"]}),
              repo.schedule_table_file("Tamil Nadu", "2025-26", "Sch20RC7"))
    df = service.imported_schedules("Tamil Nadu", "2025-26")
    assert df.UID.tolist() == ["b", "a"] and service.last_import(df) == "2026-12-01 09:00:00"
