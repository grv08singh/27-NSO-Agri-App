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
        sandbox / "artifacts" / "a01_MasterList_db" / "Tamil Nadu" / "ML_2025-26.csv")
    assert paths.masterlist_year_regex().match("ML_2025-26.csv").group("year") == "2025-26"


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


def test_ui_scale_factor():
    import tkinter as tk
    from krishi_soft.ui import scaling
    try:
        root = tk.Tk()
    except tk.TclError:
        import pytest
        pytest.skip("no display")
    root.withdraw()
    try:
        assert scaling.setup(root, force=1.5) == 1.5
        assert (scaling.px(10), scaling.pad((4, 6)), scaling.px(-2)) == (15, (6, 9), -3)
        assert abs(float(root.tk.call("tk", "scaling")) - 2.0) < 0.01           # 1.5 x 96 dpi / 72
        f = scaling.setup(root)
        assert 0.5 < f <= 4
    finally:
        scaling.setup(root, force=1.0)
        root.destroy()


def test_selection_panel_select_all_clear_all_and_one_choice():
    import tkinter as tk
    from krishi_soft.ui.selection_panel import MANY, ONE, SelectionPanel
    try:
        root = tk.Tk()
    except tk.TclError:
        import pytest
        pytest.skip("no display")
    root.withdraw()
    try:
        changes = []
        panel = SelectionPanel(root, samples=MANY, crops=MANY, on_change=lambda: changes.append(1),
                               on_season=lambda: panel.set_crops([("03", "03 - JOWAR"), ("14", "14 - SUGARCANE")]))
        panel.set_seasons([("1", "1 · KHARIF"), ("4", "4 · RABI")])
        panel.set_samples([("1", "Central"), ("2", "State")])
        assert (panel.season(), panel.samples(), panel.crops()) == ("", [], [])        # nothing selected
        panel.season_grid.buttons["4"].invoke()                                         # one season (radio)
        assert panel.season() == "4" and changes
        grid = panel.crop_grid
        assert grid.none_var.get() and not grid.all_var.get()
        grid.bulk_buttons[0].invoke()                                                   # Select All
        assert panel.crops() == ["03", "14"] and grid.all_var.get() and not grid.none_var.get()
        grid.buttons["03"].invoke()                                                     # untick one
        assert panel.crops() == ["14"] and not grid.all_var.get()
        grid.bulk_buttons[1].invoke()                                                   # Clear All
        assert panel.crops() == [] and grid.none_var.get()

        panel.set_seasons([("1", "1 · KHARIF"), ("4", "4 · RABI")])
        panel.set_samples([("1", "Central"), ("2", "State")])
        panel.select_first(sample=True)                                                 # arrival: first ones
        assert (panel.season(), panel.samples(), panel.crops()) == ("1", ["1"], [])
        assert list(panel.crop_grid.buttons) == ["03", "14"]                            # season's crops loaded

        bare = SelectionPanel(root, samples=None, crops=None)                           # Module 3: Season only
        assert bare.crop_grid is None and bare.crops() == []
        plain = SelectionPanel(root, samples=None, crops=MANY, bulk=False)              # 6.2: no Select All
        assert not plain.crop_grid.bulk_buttons

        one = SelectionPanel(root, samples=None, crops=ONE)
        assert one.sample_grid is None and not one.crop_grid.bulk_buttons
        one.set_crops([("03", "JOWAR"), ("14", "SUGARCANE")])
        one.crop_grid.buttons["03"].invoke()
        one.crop_grid.buttons["14"].invoke()
        assert one.crops() == ["14"] and one.crop() == "14"                             # radio: one only
    finally:
        root.destroy()


def test_inbox_waiting_and_move_processed(sandbox):
    from krishi_soft.core import inbox, paths
    root = paths.import_schedules_dir()
    (root / "TN").mkdir()
    for name in ("TN/a.mdb", "b.mdb", "~$lock.mdb", "notes.txt"):
        (root / name).write_text("x")
    assert sorted(f.name for f in inbox.waiting(root, ["*.mdb"])) == ["a.mdb", "b.mdb"]     # no lock / other files
    moved, problems = inbox.move_processed(inbox.waiting(root, ["*.mdb"]), root)
    assert problems == [] and sorted(p.relative_to(paths.processed_dir(root)).parts[1:] for p in moved) == [
        ("TN", "a.mdb"), ("b.mdb",)]
    assert inbox.waiting(root, ["*.mdb"]) == []                     # the processed folder is not looked in
    assert (root / "~$lock.mdb").exists() and (root / "notes.txt").exists()


def test_validation_is_the_first_crop_estimates_sub_module():
    """F49: Validate Schedules = 6.1 under Crop Estimates (6); Status Report = 7; the heading opens 6.1."""
    from krishi_soft.modules import registry
    from krishi_soft.modules.m06_estimates.page_validation import ValidationPage
    assert [m.key for m in registry.MODULES] == ["2", "3", "4", "5", "6", "6.1", "6.2", "6.3", "6.4", "6.5",
                                                 "7", "7.1", "7.2", "7.3", "7.4"]
    assert [m.title for m in registry.MODULES if m.parent == "6"] == [
        "Validate Schedules", "Prepare Estimate", "Information Accompanying", "T-test", "Confidential Sheet"]
    assert registry.spec("6").page is ValidationPage and registry.spec(6).key == "6.1"
    assert registry.spec("7").title == "RC7 Preparation"


def test_renamed_output_folders_are_moved_once(sandbox):
    """F50: a06_validation -> a06_1_Validation, a07_Estimates -> a06_2_Estimates, a08_Generated_RC7 ->
    a07_Status_Report; files kept; an empty new folder is replaced; both holding files -> warning, nothing moved."""
    from krishi_soft.core import paths
    art = sandbox / "artifacts"
    (art / "a06_validation" / "TN" / "2025-26").mkdir(parents=True)
    (art / "a06_validation" / "TN" / "2025-26" / "validation_failed.csv").write_text("x", encoding="utf-8")
    (art / "a07_Estimates" / "TN").mkdir(parents=True)
    (art / "a07_Estimates" / "TN" / "All_Crops.csv").write_text("y", encoding="utf-8")
    (art / "a06_2_Estimates").mkdir()                                       # empty: made by the app
    (art / "a08_Generated_RC7" / "TN").mkdir(parents=True)
    (art / "a07_Status_Report" / "TN").mkdir(parents=True)                  # both hold something
    msgs = paths.migrate_renamed_folders()
    assert paths.validation_dir("TN", "2025-26").joinpath("validation_failed.csv").read_text(encoding="utf-8") == "x"
    assert (art / "a06_2_Estimates" / "TN" / "All_Crops.csv").exists()
    assert not (art / "a06_validation").exists() and not (art / "a07_Estimates").exists()
    assert (art / "a08_Generated_RC7").exists() and sum(m.startswith("WARNING") for m in msgs) == 1
    assert [m for m in paths.migrate_renamed_folders() if not m.startswith("WARNING")] == []     # once


def test_renamed_folder_moved_file_by_file_when_windows_refuses(sandbox, monkeypatch):
    """F50: a folder held open by another program cannot be renamed on Windows — its files are moved one by one."""
    from pathlib import Path
    from krishi_soft.core import paths
    old = sandbox / "artifacts" / "a07_Estimates" / "TN" / "2025-26" / "KHARIF"
    old.mkdir(parents=True)
    (old / "03_KHARIF_JOWAR.xlsx").write_bytes(b"book")

    def refuse(self, target):
        raise PermissionError(5, "Access is denied")
    monkeypatch.setattr(Path, "rename", refuse)
    msgs = paths.migrate_renamed_folders()
    assert msgs == [f"Moved the files of {sandbox / 'artifacts' / 'a07_Estimates'} -> "
                    f"{sandbox / 'artifacts' / 'a06_2_Estimates'}"]
    assert paths.crop_workbook_file("TN", "2025-26", "KHARIF", "03", "JOWAR").read_bytes() == b"book"
    assert not (sandbox / "artifacts" / "a07_Estimates").exists()
