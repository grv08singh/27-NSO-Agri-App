"""Every path of the app is built here from config.toml (krishi_soft.config)."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from krishi_soft import config


def _s():
    return config.get()


def safe_name(name: str) -> str:
    """A state name usable as a Windows folder name."""
    return re.sub(r'[<>:"/\\|?*]', "", str(name)).strip()


# ---------------------------------------------------------------- top-level folders
def import_masterlist_dir() -> Path:
    return _s().folder("import_masterlist")


def import_schedules_dir() -> Path:
    return _s().folder("import_schedules")


def processed_dir(drop_folder: Path) -> Path:
    """Imported files of a drop folder (Modules 1, 2) are moved into this sub-folder of it (core/inbox)."""
    return Path(drop_folder) / _s().folders["processed"]


def artifacts_dir() -> Path:
    return _s().folder("artifacts")


def resources_dir() -> Path:
    return _s().folder("resources")


def app_log_file() -> Path:
    return _s().folder("logs") / _s().files["app_log"]


def _art(key: str) -> Path:
    return artifacts_dir() / _s().artifacts[key]


def migrate_renamed_folders() -> list[str]:
    """Move artifact folders of an earlier name ([artifacts_renamed] of config.toml) to their current name, once
    (called at start-up; owner, 2026-12-04, F50). The new folder must not exist yet — or be empty; when both hold
    files nothing is moved and a warning is returned. Returns one message per folder handled."""
    msgs = []
    for old_name, key in _s().renamed.items():
        old, new = artifacts_dir() / old_name, _art(key)
        if not old.is_dir() or old == new:
            continue
        if new.is_dir() and not any(new.iterdir()):
            new.rmdir()                                   # an empty folder made by the app: replace it
        if new.exists():
            msgs.append(f"WARNING: both {old} and {new} exist — move the files of {old_name} by hand")
            continue
        try:
            old.rename(new)
            msgs.append(f"Moved {old} -> {new}")
        except OSError:                                   # Windows refuses while a window / watcher holds the folder
            msgs += _move_contents(old, new)
    return msgs


def _move_contents(old: Path, new: Path) -> list[str]:
    """Fallback of migrate_renamed_folders: move file by file, then remove the emptied old folders (an old folder
    still held open by another program stays, empty)."""
    failed = []
    for f in sorted(p for p in old.rglob("*") if p.is_file()):
        dest = new / f.relative_to(old)
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            f.replace(dest)
        except OSError as e:                              # e.g. the workbook is open in Excel
            failed.append(f"{f.name} ({e.strerror})")
    for d in sorted((p for p in old.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True) + [old]:
        try:
            d.rmdir()
        except OSError:
            pass
    if failed:
        return [f"WARNING: moved {old} -> {new} except {len(failed)} file(s) in use: " + ", ".join(failed[:5])]
    left = " (the empty old folder is still open in another program; delete it later)" if old.exists() else ""
    return [f"Moved the files of {old} -> {new}{left}"]


# ---------------------------------------------------------------- a00 common db
def crop_info_file() -> Path:
    return _art("common_db") / _s().files["crop_info"]


def lgd_villages_file() -> Path:
    """Village LGD look-up (gzip CSV) used by Module 2 for VILL_LGD."""
    return _art("common_db") / _s().files["lgd_villages"]


def district_info_file() -> Path:
    return _art("common_db") / _s().files["district_info"]


def state_info_file() -> Path:
    return _art("common_db") / _s().files["state_info"]


# ---------------------------------------------------------------- a01 master list
def masterlist_root() -> Path:
    return _art("masterlist_db")


def masterlist_file(state: str, year: str) -> Path:
    name = _s().files["masterlist"].format(state=safe_name(state), year=year)
    return masterlist_root() / safe_name(state) / name


def ml_errors_file(state: str | None = None) -> Path:
    """Import_ML_errors.csv next to the state's Master Lists (no state: in the Master List folder itself)."""
    root = masterlist_root()
    return (root / safe_name(state) if state else root) / _s().files["ml_errors"]


def masterlist_glob() -> str:
    """Glob (relative to masterlist_root) matching every master list file."""
    return "*/" + _s().files["masterlist"].format(state="*", year="*")


def masterlist_year_regex() -> re.Pattern:
    """Regex with the group 'year' (and 'state' when the name has {state}) matching a master list file name."""
    pat = re.escape(_s().files["masterlist"])
    pat = pat.replace(re.escape("{state}"), r"(?P<state>.+)").replace(re.escape("{year}"),
                                                                       r"(?P<year>\d{4}-\d{2})")
    return re.compile("^" + pat + "$")


# ---------------------------------------------------------------- a02 imported schedules
def schedules_dir(state: str, year: str) -> Path:
    return _art("imported_schedules") / safe_name(state) / year


# ---------------------------------------------------------------- a03 control register
def control_register_summary_file(state: str, year: str, view: str, season: str, sample: str) -> Path:
    """Module 3 table of one season (its name) and sample (Central / State): view 'ro' (Control Register, CR) or
    'crop' (Crop-Wise CR)."""
    key = "cr_crop" if view == "crop" else "cr_ro"
    return control_register_file(state, year).parent / _s().files[key].format(season=safe_name(season),
                                                                             sample=safe_name(sample))


def control_register_file(state: str, year: str) -> Path:
    return _art("control_register") / safe_name(state) / year / _s().files["control_register"]


# ---------------------------------------------------------------- a04 NR
def nr_dir(state: str, year: str, day: date, season: str | None = None) -> Path:
    """<date>/ for all seasons; <date>/Season_<code>/ when the NR is generated for one season."""
    d = _art("nr") / safe_name(state) / year / day.isoformat()
    return d / _s().files["nr_season_dir"].format(season=safe_name(season)) if season else d


def central_nr_file(state: str, year: str, day: date, season: str | None, crop: str) -> Path:
    """The Central NR list of one crop (crop: '03_JOWAR', CROP_CD + CROP_NM)."""
    return nr_dir(state, year, day, season) / _s().files["central_nr"].format(crop=safe_name(crop))


def state_nr_file(state: str, year: str, day: date, season: str | None, crop: str) -> Path:
    return nr_dir(state, year, day, season) / _s().files["state_nr"].format(crop=safe_name(crop))


# ---------------------------------------------------------------- a05 schedule print / edits
def schedule_print_dir(state: str, year: str) -> Path:
    return _art("schedule_print") / safe_name(state) / year


def schedule_docx_file(state: str, year: str, uid: str) -> Path:
    return schedule_print_dir(state, year) / _s().files["schedule_docx"].format(uid=uid)


def edit_log_file(state: str, year: str) -> Path:
    return schedule_print_dir(state, year) / _s().files["edit_log"]


def schedule_template() -> Path:
    return resources_dir() / _s().files["schedule_template"]


def cotton_template_file() -> Path:
    """resources/cotton_estimate_template.xlsx (Module 6 cotton)."""
    return resources_dir() / _s().files["cotton_template"]


# ---------------------------------------------------------------- a06 validation
def validation_dir(state: str, year: str) -> Path:
    return _art("validation") / safe_name(state) / year


def validated_dir(state: str, year: str) -> Path:
    return validation_dir(state, year) / _s().files["validated_dir"]


def validation_failed_file(state: str, year: str) -> Path:
    return validation_dir(state, year) / _s().files["validation_failed"]


def ignored_errors_file(state: str, year: str) -> Path:
    return validation_dir(state, year) / _s().files["ignored_errors"]


def validation_done_file(state: str, year: str) -> Path:
    """Module 6.1: crops validated, with the fingerprint of their schedules (core/done_log.py)."""
    return validation_dir(state, year) / _s().files["done_log"]


# ---------------------------------------------------------------- a07 estimates
def estimates_dir(state: str, year: str, season_name: str) -> Path:
    """artifacts/a06_2_Estimates/<State>/<Year>/<Season Name>/ (Sub-modules 6.2 - 6.5)"""
    return _art("estimates") / safe_name(state) / year / safe_name(season_name)


def all_est_values_file(state: str, year: str, season_name: str) -> Path:
    return estimates_dir(state, year, season_name) / _s().files["all_est_values"]


def district_area_file(state: str, year: str, season_name: str) -> Path:
    return estimates_dir(state, year, season_name) / _s().files["district_area"]


def crop_workbook_file(state: str, year: str, season_name: str, crop_cd: str, crop_nm: str) -> Path:
    """<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx"""
    return estimates_dir(state, year, season_name) / _s().files["crop_workbook"].format(
        crop_cd=safe_name(crop_cd), season_name=safe_name(season_name), crop_nm=safe_name(crop_nm))


def crop_pdf_file(state: str, year: str, season_name: str, crop_cd: str, crop_nm: str) -> Path:
    """<Crop_cd>_<Season Name>_<Crop_Nm>.pdf"""
    return estimates_dir(state, year, season_name) / _s().files["crop_pdf"].format(
        crop_cd=safe_name(crop_cd), season_name=safe_name(season_name), crop_nm=safe_name(crop_nm))


def all_crops_file(state: str, year: str, season_name: str) -> Path:
    return estimates_dir(state, year, season_name) / _s().files["all_crops"]


def estimates_done_file(state: str, year: str, season_name: str) -> Path:
    """6.2 - 6.5: crops prepared, with the fingerprint of their inputs (core/done_log.py)."""
    return estimates_dir(state, year, season_name) / _s().files["done_log"]


# ---------------------------------------------------------------- a08 status report
def status_report_dir(state: str, year: str, season_name: str) -> Path:
    """artifacts/a07_Status_Report/<State>/<Year>/<Season Name>/ (Module 7)"""
    return _art("status_report") / safe_name(state) / year / safe_name(season_name)


def rc7_file(state: str, year: str, season_name: str) -> Path:
    """7.1: RC7.csv (Central and State rows of the season); input of 7.2 and 7.3."""
    return status_report_dir(state, year, season_name) / _s().files["rc7_out"]


def tables_file(state: str, year: str, season_name: str) -> Path:
    """7.2: Tables.xlsx"""
    return status_report_dir(state, year, season_name) / _s().files["tables_xlsx"]


def annexures_file(state: str, year: str, season_name: str) -> Path:
    """7.3: Annexures.xlsx"""
    return status_report_dir(state, year, season_name) / _s().files["annexures_xlsx"]


def annex_input_file(state: str, year: str, season_name: str, annex: str) -> Path:
    """7.3: the values of Annex-XVI / XVII / XVIII (annex 'XVI' ...) typed on the page for that year (F54)."""
    return status_report_dir(state, year, season_name) / _s().files[f"annex_{annex.lower()}_csv"]


def status_model_file() -> Path:
    """7.2 / 7.3: formulas of the reference report workbooks (tools/make_status_report_model.py)."""
    return resources_dir() / _s().files["status_model"]


def status_tables_template() -> Path:
    return resources_dir() / _s().files["status_tables_template"]


def status_annexures_template() -> Path:
    return resources_dir() / _s().files["status_annexures_template"]


def charts_file(state: str, year: str, season_name: str) -> Path:
    """7.4: Charts.xlsx"""
    return status_report_dir(state, year, season_name) / _s().files["charts_xlsx"]


# ---------------------------------------------------------------- run reports
def run_reports_dir() -> Path:
    return _art("run_reports")


def import_patterns(kind: str) -> list[str]:
    return list(_s().imports.get(f"{kind}_patterns", []))
