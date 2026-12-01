"""Module 1 — Import Master List (README §6, Module 1)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

import pandas as pd

from krishi_soft.core import inbox, lookups, paths, repo
from krishi_soft.core.codes import clean, crop4, crop_cd, pad, strip_zeros
from krishi_soft.core.csv_store import write_csv_atomic
from krishi_soft.core.log import get_logger
from krishi_soft.core.report import RunReport
from krishi_soft.core.uid import ML_PARTS, invalid_parts, missing_parts, ml_uid, state_from_exptid
from krishi_soft.core.years import normalize_label, year_from_filename
from krishi_soft.modules.m01_master_list import checks
from krishi_soft.modules.m01_master_list.reader import ML_COLUMNS, read_sheets

DERIVED = ["UID", "CROP_CD", "CROP_NM", "TIMESTAMP"]
VILLAGE = ["VILL_NM", "VILL_LGD"]          # filled by Module 2 from the schedules (Block 1) — kept on re-import
OUT_COLUMNS = ML_COLUMNS + DERIVED + VILLAGE
ERROR_COLUMNS = ["STATE", "YEAR", "FILE", "SHEET", "ROW", "COLUMN", "VALUE", "PROBLEM", "CHECKED_ON"]
log = get_logger(__name__)

Progress = Callable[[int, int, str], None]


def input_files() -> list[Path]:
    """Master List files waiting in the drop folder (not the ones already imported: core/inbox)."""
    return inbox.waiting(paths.import_masterlist_dir(), paths.import_patterns("masterlist"))


def _move_imported(files: list[Path], rep: RunReport) -> None:
    """The files that were read go to the drop folder's processed sub-folder (not imported again); a file that
    could not be read stays for the user to fix."""
    if not files:
        return
    root = paths.import_masterlist_dir()
    moved, problems = inbox.move_processed(files, root)
    for p in problems:
        rep.warning(p)
    if moved:
        rep.messages.append(f"{len(moved)} imported file(s) moved to {paths.processed_dir(root)} (not imported again)")


def _prepare_sheet(sheet, expected: str, rep: RunReport, rel: str) -> pd.DataFrame:
    """Rows of one sheet that pass the year and UID checks, with UID; issues go to `rep`."""
    d = sheet.data.reindex(columns=ML_COLUMNS, fill_value="")
    d["_LABEL"] = d["YEAR"].map(normalize_label)
    wrong = d[d["_LABEL"] != expected]
    for raw_year, g in wrong.groupby("YEAR", sort=True):
        rep.error(f"YEAR '{raw_year or '(blank)'}' found, file is for {expected} — {len(g)} rows not imported",
                  FILE=rel, SHEET=sheet.name, ROW=f"{g.index.min()}-{g.index.max()}", YEAR=raw_year)
    d = d[d["_LABEL"] == expected].copy()
    d["YEAR"] = expected
    no_state = d["STATE"] == ""
    d.loc[no_state, "STATE"] = d.loc[no_state, "EXPTID"].map(state_from_exptid)
    d["STATE"] = d["STATE"].map(lambda v: pad(v, 2))
    d["CROPCODE"] = d["CROPCODE"].map(crop4)
    d["UID"] = [ml_uid(r) for r in d.to_dict("records")]
    for idx, r in d.iterrows():
        problems = invalid_parts(r, ML_PARTS)
        if r["UID"] == "" or problems:
            d.at[idx, "UID"] = ""
            text = "; ".join(filter(None, [
                f"missing {', '.join(missing_parts(r, ML_PARTS))}" if missing_parts(r, ML_PARTS) else "",
                f"not a number: {', '.join(problems)}" if problems else ""]))
            rep.error(f"{text} — row not imported", FILE=rel, SHEET=sheet.name, ROW=str(idx), YEAR=r["YEAR"])
    bad = d[d["UID"] == ""]
    d = d[d["UID"] != ""].drop(columns="_LABEL")
    d["_ROW"] = d.index.astype(str)
    return d


def import_master_lists(progress: Progress | None = None) -> RunReport:
    rep = RunReport("Import Master List")
    files = input_files()
    if not files:
        rep.error(f"no Master List files found in {paths.import_masterlist_dir()}")
        return rep
    root = paths.import_masterlist_dir()
    sheet_rows, frames, read_ok = [], [], []
    checked: set[tuple[str, str]] = set()                     # (STATE code, YEAR) of the files read
    for i, f in enumerate(files, 1):
        rel = str(f.relative_to(root))
        if progress:
            progress(i, len(files), rel)
        expected = year_from_filename(f.name)
        if expected is None:
            rep.error("year missing in file name (e.g. ..._2025-26.xlsx) — file not imported", FILE=rel)
            continue
        try:
            sheets, skipped = read_sheets(f)
        except Exception as e:                      # unreadable / locked file
            rep.error(f"cannot read file: {e}", FILE=rel)
            continue
        if not sheets:
            rep.error("no sheet with a Master List header (YEAR, SEASONCODE, CROPCODE)", FILE=rel, YEAR=expected)
        else:
            read_ok.append(f)
        n_file = len(rep.issues)
        _check_file(sheets, rel, rep)
        for s in sheets:
            n_err = len(rep.issues)
            d = _prepare_sheet(s, expected, rep, rel)
            d["_MTIME"] = f.stat().st_mtime
            d["_SRC"] = f"{rel} | {s.name}"
            frames.append(d)
            sheet_rows.append({"FILE": rel, "SHEET": s.name, "ROWS_READ": len(s.data),
                               "ROWS_OK": len(d), "ROWS_NOT_IMPORTED": len(s.data) - len(d),
                               "ISSUES": len(rep.issues) - n_err})
        for name in skipped:
            sheet_rows.append({"FILE": rel, "SHEET": name, "ROWS_READ": 0, "ROWS_OK": 0,
                               "ROWS_NOT_IMPORTED": 0, "ISSUES": 0, "NOTE": "no header, skipped"})
        code = _file_state(sheets)
        for issue in rep.issues[n_file:]:                    # every problem of this file: its state and year
            issue.setdefault("STATE_CODE", code)
            issue.setdefault("YEAR", expected)
        checked.add((code, expected))
    rep.summary["Sheets read"] = pd.DataFrame(sheet_rows).fillna("")
    good = [d for d in frames if not d.empty]
    if not good:
        _save_errors(rep, checked, lookups.load_state_info())
        _move_imported(read_ok, rep)
        rep.save_issues("masterlist_errors")
        return rep

    allrows = pd.concat(good, ignore_index=True).sort_values("_MTIME", kind="stable")
    n_before = len(allrows)
    allrows = allrows.drop_duplicates("UID", keep="last")       # newest file wins
    rep.messages.append(f"{n_before - len(allrows)} duplicate rows (same UID on several sheets/files) merged")

    _add_crop_columns(allrows, rep)
    state_info = lookups.ensure_states({
        code: (g["STATENAME"].mode().iat[0] if (g["STATENAME"] != "").any() else "",
               g["SHORTSTATE"].mode().iat[0] if (g["SHORTSTATE"] != "").any() else "")
        for code, g in allrows.groupby("STATE")})
    _update_district_info(allrows, state_info, rep)
    rep.summary["Saved"] = _save(allrows, state_info)
    _save_errors(rep, checked, state_info)
    _move_imported(read_ok, rep)
    rep.save_issues("masterlist_errors")
    log.info("Master List import: %s files, %s rows, %s issues", len(files), len(allrows), len(rep.issues))
    return rep


def _report_info_update(upd: lookups.InfoUpdate, file_name: str, what: str, key_cols: list[str],
                        rep: RunReport, hint: str = "") -> None:
    if not upd.added.empty:
        rep.summary[f"{file_name} — added"] = upd.added
        rep.messages.append(f"{len(upd.added)} new {what} added to {file_name}{hint}")
    for r in upd.dropped.to_dict("records"):
        key = ", ".join(f"{c} {r.get(c, '')}" for c in key_cols)
        rep.warning(f"{file_name}: duplicate row removed ({key}: {' | '.join(str(v) for v in r.values())}) "
                    "— the first row for this key is kept")


def _update_district_info(rows: pd.DataFrame, state_info: pd.DataFrame, rep: RunReport) -> None:
    """district_info.csv: one row per STATE + DISTRICT; warn when a district is spelt differently."""
    upd = lookups.add_missing_districts(rows, dict(zip(state_info["STATE"], state_info["STATENAME"])))
    _report_info_update(upd, paths.district_info_file().name, "districts", ["STATE", "DISTRICT"], rep)
    for (state, district), names in upd.conflicts.items():
        rep.warning(f"District {district} of STATE {state} is named differently in the Master Lists "
                    f"({' / '.join(names)}) — new rows use '{names[0]}'")


def _add_crop_columns(rows: pd.DataFrame, rep: RunReport) -> None:
    upd = lookups.add_missing_crops(rows[["STATE", "SEASONCODE", "CROPCODE", "CROPNAME"]])
    _report_info_update(upd, paths.crop_info_file().name, "crops", ["STATE", "SEASON", "CROPCODE"], rep,
                        " (fill MAX_WEIGHT there; check CROP_NM)")
    info = lookups.load_crop_info()
    if info.file_missing:
        rep.error(f"{paths.crop_info_file()} not found — CROP_NM left blank")
    for msg in info.duplicate_messages():
        rep.error(msg)
    for msg in info.crop_cd_messages():
        rep.warning(msg)
    rows["CROP_CD"] = rows["CROPCODE"].map(crop_cd)
    keys = [lookups.crop_key(s, se, c) for s, se, c in zip(rows["STATE"], rows["SEASONCODE"], rows["CROPCODE"])]
    rows["CROP_NM"] = [info.name(k) for k in keys]
    if not info.file_missing:
        missing = pd.DataFrame([k for k in keys if not info.has(k)], columns=["STATE", "SEASON", "CROPCODE"])
        for state, g in missing.groupby("STATE"):
            combos = sorted({f"{s}/{c}" for s, c in zip(g["SEASON"], g["CROPCODE"])})
            rep.warning(f"STATE {state}: {len(combos)} season/crop codes not in crop_info.csv "
                        f"({', '.join(combos)}) — CROP_NM blank for {len(g)} rows")


def _save(rows: pd.DataFrame, state_info: pd.DataFrame) -> pd.DataFrame:
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    names = dict(zip(state_info["STATE"], state_info["STATENAME"]))
    out = []
    compare = [c for c in OUT_COLUMNS if c not in ["TIMESTAMP"] + VILLAGE]
    for (code, year), g in rows.groupby(["STATE", "YEAR"]):
        state = names.get(code) or f"State {code}"
        path = paths.masterlist_file(state, year)
        new = g.reindex(columns=OUT_COLUMNS, fill_value="").copy()
        old = repo.load_cached(path)
        old_ts, old_sig = {}, {}
        if not old.empty:
            old = old.reindex(columns=OUT_COLUMNS, fill_value="")
            old_sig = dict(zip(old["UID"], old[compare].agg("\x1f".join, axis=1)))
            old_ts = dict(zip(old["UID"], old["TIMESTAMP"]))
        sig = new[compare].agg("\x1f".join, axis=1)
        unchanged = [u in old_ts and old_sig.get(u) == s for u, s in zip(new["UID"], sig)]
        if not old.empty:                                    # village name / LGD come from Module 2: keep them
            for c in VILLAGE:
                new[c] = new["UID"].map(dict(zip(old["UID"], old[c]))).fillna("")
        new["TIMESTAMP"] = [old_ts[u] if keep else now for u, keep in zip(new["UID"], unchanged)]
        is_new = [u not in old_ts for u in new["UID"]]
        merged = new if old.empty else pd.concat([old[~old["UID"].isin(set(new["UID"]))], new],
                                                 ignore_index=True)
        merged = merged.sort_values(["SEASONCODE", "SAMPLE", "CROPCODE", "DISTRICT", "SELORDER", "EXPT"])
        repo.save(merged[OUT_COLUMNS], path)
        out.append({"STATE": state, "YEAR": year, "NEW": sum(is_new), "UPDATED": len(new) - sum(unchanged) - sum(is_new),
                    "UNCHANGED": sum(unchanged), "TOTAL_IN_FILE": len(merged), "FILE": str(path)})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- Master List checks (Import_ML_errors.csv)
def _file_state(sheets) -> str:
    """The STATE code most rows of a file have ('' if none)."""
    parts = []
    for s in sheets:                                          # STATE, else the state part of EXPTID (as the import)
        st = s.data["STATE"] if "STATE" in s.data.columns else pd.Series("", index=s.data.index)
        ex = s.data["EXPTID"] if "EXPTID" in s.data.columns else pd.Series("", index=s.data.index)
        parts.append(pd.Series([v if v else state_from_exptid(e) for v, e in zip(st, ex)], dtype=str))
    codes = pd.concat(parts, ignore_index=True) if parts else pd.Series(dtype=str)
    codes = codes.map(lambda v: pad(v, 2))
    codes = codes[codes.str.fullmatch(r"\d{2}")]
    return codes.mode().iat[0] if len(codes) else ""


def _check_file(sheets, rel: str, rep: RunReport) -> None:
    """The KrishiSoft Master List rules (checks.py) on all sheets of one file; problems -> run report errors."""
    if not sheets:
        return
    df = pd.concat([s.data.assign(_SHEET=s.name, _ROW=s.data.index.astype(str)) for s in sheets],
                   ignore_index=True)
    present = set().union(*(s.columns for s in sheets))
    for i in checks.check_file(df, present):
        rep.error(i["PROBLEM"], FILE=rel, SHEET=i["SHEET"], ROW=str(i["ROW"]), COLUMN=i["COLUMN"],
                  VALUE=i["VALUE"])


def _save_errors(rep: RunReport, checked: set[tuple[str, str]], state_info) -> list:
    """Import_ML_errors.csv of every state whose files were read: the errors of this import for those years
    (rows of other years kept); a file whose state is unknown goes to the Master List folder's own file."""
    names = dict(zip(state_info["STATE"], state_info["STATENAME"])) if state_info is not None and \
        len(state_info) else {}
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    rows = [{"STATE": i.get("STATE_CODE", ""), "YEAR": i.get("YEAR") or "", "FILE": i.get("FILE", ""),
             "SHEET": i.get("SHEET", ""), "ROW": i.get("ROW", ""), "COLUMN": i.get("COLUMN", ""),
             "VALUE": i.get("VALUE", ""), "PROBLEM": i["ERROR"], "CHECKED_ON": now}
            for i in rep.issues if i["LEVEL"] == "ERROR"]
    new = pd.DataFrame(rows, columns=ERROR_COLUMNS)
    written = []
    for code in sorted({c for c, _y in checked} | set(new["STATE"])):
        state = names.get(code, "") if code else ""
        path = paths.ml_errors_file(state or None)
        years = {y for c, y in checked if c == code}
        old = repo.load_cached(path).reindex(columns=ERROR_COLUMNS, fill_value="")
        old = old[~((old["STATE"] == code) & old["YEAR"].isin(years))]
        mine = new[new["STATE"] == code]
        out = pd.concat([old, mine], ignore_index=True) if not old.empty else mine
        write_csv_atomic(out.reindex(columns=ERROR_COLUMNS), path)
        written.append(path)
    if written:
        rep.messages.append(f"Master List checks: {len(new)} error(s) — saved in "
                            + ", ".join(str(p) for p in written))
    return written

