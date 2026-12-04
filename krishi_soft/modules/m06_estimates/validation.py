"""Module 6 — Validate Schedules (README §6, Module 6)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.codes import clean, crop_cd, strip_zeros
from krishi_soft.core.repo import ALL_TABLES, RC7
from krishi_soft.modules.m06_validation.rules import RuleContext, run_rules

SCHEDULE_COLUMNS = ["STAT", "YR", "SESON", "ST", "CROPCODE", "DIST", "VILL", "EXPNO", "CROPER"]  # from Sch20RC7
FAILED_COLUMNS = SCHEDULE_COLUMNS + ["ERROR_FIELD", "ERROR"]            # validation_failed.csv / screen
IGNORED_COLUMNS = ["IGNORED_ON", "UID"] + FAILED_COLUMNS                 # ignored_errors.csv
BLOCK_FIELDS = {"Sch20Block5p1": ["WEIGHT", "NETWEIGHT"], "Sch20Block9P1": ["CROPCOND", "AFF"],
                "Sch20Block10": ["L1", "L2"]}


@dataclass(frozen=True)
class Selection:
    """The schedules to validate: one season, one sample, the chosen crops (CROP_CD; none = all crops)."""
    season: str | None = None
    sample: str | None = None
    crops: tuple[str, ...] = ()

    def mask(self, season: pd.Series, sample: pd.Series, cropcode: pd.Series) -> pd.Series:
        m = pd.Series(True, index=season.index)
        if self.season:
            m &= season.map(strip_zeros) == strip_zeros(self.season)
        if self.sample:
            m &= sample.map(strip_zeros) == strip_zeros(self.sample)
        if self.crops:
            m &= cropcode.map(crop_cd).isin(set(self.crops))
        return m

    @property
    def everything(self) -> bool:
        return not (self.season or self.sample or self.crops)


ALL = Selection()


def options(state: str, year: str) -> dict:
    """Seasons [(code, name)], samples [code], crops per season {code: [(CROP_CD, CROP_NM)]} of the Master List."""
    ml = repo.load_masterlist(state, year) if state and year else pd.DataFrame()
    if ml.empty:
        return {"seasons": [], "samples": [], "crops": {}}
    s = ml.assign(_S=ml["SEASONCODE"].map(strip_zeros))
    seasons = (s[["_S", "SEASONNAME"]].drop_duplicates("_S")
               .assign(_n=lambda d: pd.to_numeric(d["_S"], errors="coerce")).sort_values(["_n", "_S"]))
    samples = sorted({strip_zeros(x) for x in ml["SAMPLE"] if strip_zeros(x)}, key=lambda x: (len(x), x))
    crops = {}
    for code, g in s.groupby("_S"):
        cd = g["CROPCODE"].map(crop_cd) if "CROP_CD" not in g.columns else g["CROP_CD"]
        nm = g["CROP_NM"] if "CROP_NM" in g.columns else pd.Series("", index=g.index)
        pairs = {}
        for c, n in zip(cd, nm):
            if c and (c not in pairs or (not pairs[c] and n)):
                pairs[c] = n
        crops[code] = sorted(pairs.items(), key=lambda kv: (len(kv[0]), kv[0]))
    return {"seasons": list(zip(seasons["_S"], seasons["SEASONNAME"].str.strip())), "samples": samples,
            "crops": crops}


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


def ignore_errors(state: str, year: str, uids: list[str], sel: Selection = ALL) -> ValidationResult:
    """Ignore every current error of the given schedules, then validate again.

    The errors are appended to ignored_errors.csv (with date and time); a schedule whose errors are all
    ignored is treated as passed and copied to validated/. An ignore matches UID + ERROR_FIELD + the exact
    ERROR text, so a different error appearing later (e.g. after an edit) makes the schedule fail again.
    """
    current = validate(state, year, sel)
    chosen = current.failed[current.failed["UID"].isin(set(uids))]
    if not chosen.empty:
        path = paths.ignored_errors_file(state, year)
        old = repo.load_cached(path)
        new = chosen.assign(IGNORED_ON=f"{datetime.now():%Y-%m-%d %H:%M:%S}")[IGNORED_COLUMNS]
        both = pd.concat([old, new], ignore_index=True) if not old.empty else new
        repo.save(both.drop_duplicates(["UID", "ERROR_FIELD", "ERROR"], keep="first"), path)
    return validate(state, year, sel)


# ---------------------------------------------------------------- validation
def validate(state: str, year: str, sel: Selection = ALL) -> ValidationResult:
    """Validate the schedules of the selection (season, sample, crops; ALL = every schedule). Schedules outside the
    selection keep their result: their rows stay in validated/ and in validation_failed.csv."""
    failed_file = paths.validation_failed_file(state, year)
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
    rows = rows[sel.mask(rows["SESON"], rows["ST"], rows["CROPCODE"])]
    if rows.empty:
        raise ValueError("No imported schedule for this season, sample and crop(s)")
    chosen = set(rows["UID"])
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

    vdir = paths.validated_dir(state, year)        # the selection's schedules rebuilt every run (README F11)
    vdir.mkdir(parents=True, exist_ok=True)
    keep = set(passed)
    for t in ALL_TABLES:
        path = repo.schedule_table_file(state, year, t, stage="validated")
        old = repo.load_cached(path) if not sel.everything else pd.DataFrame()
        df = tables.get(t, pd.DataFrame())
        others = old[~old["UID"].isin(chosen)] if not old.empty and "UID" in old.columns else pd.DataFrame()
        mine = df[df["UID"].isin(keep)] if not df.empty else pd.DataFrame()
        out = pd.concat([others, mine], ignore_index=True) if not others.empty else mine
        if not out.empty or path.exists():
            repo.save(out if not out.empty else df.iloc[0:0], path)
    failed = pd.DataFrame(failures, columns=FAILED_COLUMNS + ["UID"])
    old_failed = repo.load_cached(failed_file) if failed_file.exists() and not sel.everything else pd.DataFrame()
    if not old_failed.empty:                       # failures of schedules outside the selection stay listed
        old_failed = old_failed[~sel.mask(old_failed["SESON"], old_failed["ST"], old_failed["CROPCODE"])]
    all_failed = pd.concat([old_failed, failed[FAILED_COLUMNS]], ignore_index=True) if not old_failed.empty \
        else failed[FAILED_COLUMNS]
    if not all_failed.empty:
        repo.save(all_failed, failed_file)
    elif failed_file.exists():
        failed_file.unlink()
    return ValidationResult(len(rows), len(passed), failed, warnings, paths.validation_dir(state, year), n_ignored)
