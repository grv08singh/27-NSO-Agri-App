"""Module 6 — Validate Schedules (README §6, Module 6)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.codes import clean
from krishi_soft.core.repo import ALL_TABLES, RC7
from krishi_soft.modules.m06_validation.rules import RuleContext, run_rules

SCHEDULE_COLUMNS = ["STAT", "YR", "SESON", "ST", "CROPCODE", "DIST", "VILL", "EXPNO", "CROPER"]  # from Sch20RC7
FAILED_COLUMNS = SCHEDULE_COLUMNS + ["ERROR_FIELD", "ERROR"]            # validation_failed.csv / screen
IGNORED_COLUMNS = ["IGNORED_ON", "UID"] + FAILED_COLUMNS                 # ignored_errors.csv
BLOCK_FIELDS = {"Sch20Block5p1": ["WEIGHT", "NETWEIGHT"], "Sch20Block9P1": ["CROPCOND", "AFF"],
                "Sch20Block10": ["L1", "L2"]}


@dataclass
class ValidationResult:
    checked: int
    passed: int                    # includes `ignored`
    failed: pd.DataFrame           # FAILED_COLUMNS + UID (UID is not written to validation_failed.csv)
    warnings: list[str] = field(default_factory=list)
    folder: Path | None = None
    ignored: int = 0               # schedules that passed only because all their errors were ignored


def _schedule_rows(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per UID: RC7 + Block 5.1 + Block 9.1 (SRL 1) + Block 10, and _MISSING tables."""
    rows = tables[RC7].drop_duplicates("UID", keep="last").copy()
    missing = {u: [] for u in rows["UID"]}
    for t, cols in BLOCK_FIELDS.items():
        b = tables.get(t, pd.DataFrame())
        if b.empty:
            b = pd.DataFrame(columns=["UID"] + cols)
        if t == "Sch20Block9P1" and "SRL" in b.columns:
            b = b[b["SRL"].map(clean) == "1"]
        b = b.drop_duplicates("UID", keep="last").reindex(columns=["UID"] + cols, fill_value="")
        have = set(b["UID"])
        for u in missing:
            if u not in have:
                missing[u].append(t)
        rows = rows.drop(columns=[c for c in cols if c in rows.columns]).merge(b, on="UID", how="left").fillna("")
    rows["_MISSING"] = rows["UID"].map(missing)
    return rows


# ---------------------------------------------------------------- ignored errors
def _ignored_keys(state: str, year: str) -> set[tuple[str, str, str]]:
    """(UID, ERROR_FIELD, ERROR) the user chose to ignore."""
    df = repo.load_cached(paths.ignored_errors_file(state, year))
    if df.empty:
        return set()
    return set(zip(df["UID"], df["ERROR_FIELD"], df["ERROR"]))


def ignore_errors(state: str, year: str, uids: list[str]) -> ValidationResult:
    """Ignore every current error of the given schedules, then validate again.

    The errors are appended to ignored_errors.csv (with date and time); a schedule whose errors are all
    ignored is treated as passed and copied to validated/. An ignore matches UID + ERROR_FIELD + the exact
    ERROR text, so a different error appearing later (e.g. after an edit) makes the schedule fail again.
    """
    current = validate(state, year)
    chosen = current.failed[current.failed["UID"].isin(set(uids))]
    if not chosen.empty:
        path = paths.ignored_errors_file(state, year)
        old = repo.load_cached(path)
        new = chosen.assign(IGNORED_ON=f"{datetime.now():%Y-%m-%d %H:%M:%S}")[IGNORED_COLUMNS]
        both = pd.concat([old, new], ignore_index=True) if not old.empty else new
        repo.save(both.drop_duplicates(["UID", "ERROR_FIELD", "ERROR"], keep="first"), path)
    return validate(state, year)


# ---------------------------------------------------------------- validation
def validate(state: str, year: str) -> ValidationResult:
    failed_file = paths.validation_failed_file(state, year)
    if failed_file.exists():
        failed_file.unlink()
    tables = repo.load_all_tables(state, year)
    if tables[RC7].empty:
        raise ValueError(f"No imported schedules for {state} {year} — run Import Schedules first")
    crops = lookups.load_crop_info()
    warnings = list(crops.duplicate_messages())
    if crops.file_missing:
        warnings.append(f"{paths.crop_info_file()} not found — maximum-yield check skipped")
    ignored = _ignored_keys(state, year)

    failures, passed, no_max, n_ignored = [], [], set(), 0
    rows = _schedule_rows(tables)
    for row in rows.to_dict("records"):
        key = lookups.crop_key(row.get("STAT"), row.get("SESON"), row.get("CROPCODE"))
        mx = crops.max_weight(key)
        if mx is None:
            no_max.add(key)
        issues = run_rules(row, RuleContext(max_weight=mx))
        open_issues = [(f, e) for f, e in issues if (row["UID"], f, e) not in ignored]
        if open_issues:
            base = {c: clean(row.get(c, "")) for c in SCHEDULE_COLUMNS}
            failures += [{**base, "ERROR_FIELD": f, "ERROR": e, "UID": row["UID"]} for f, e in open_issues]
        else:
            passed.append(row["UID"])
            n_ignored += bool(issues)
    for k in sorted(no_max):
        warnings.append(f"no MAX_WEIGHT in crop_info.csv for STATE {k[0]}, SEASON {k[1]}, CROPCODE {k[2]} "
                        "— maximum-yield check skipped")

    vdir = paths.validated_dir(state, year)                    # rebuilt every run (README F11)
    vdir.mkdir(parents=True, exist_ok=True)
    for old in vdir.glob("*.csv"):
        old.unlink()
    keep = set(passed)
    for t in ALL_TABLES:
        df = tables.get(t, pd.DataFrame())
        if not df.empty:
            repo.save(df[df["UID"].isin(keep)], repo.schedule_table_file(state, year, t, stage="validated"))
    failed = pd.DataFrame(failures, columns=FAILED_COLUMNS + ["UID"])
    if not failed.empty:
        repo.save(failed[FAILED_COLUMNS], failed_file)
    return ValidationResult(len(rows), len(passed), failed, warnings, paths.validation_dir(state, year), n_ignored)
