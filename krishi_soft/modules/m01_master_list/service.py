"""Module 1 — Import Master List (README §6, Module 1)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

import pandas as pd

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.codes import clean, crop4, crop_cd, pad
from krishi_soft.core.log import get_logger
from krishi_soft.core.report import RunReport
from krishi_soft.core.uid import ML_PARTS, invalid_parts, missing_parts, ml_uid, state_from_exptid
from krishi_soft.core.years import normalize_label, year_from_filename
from krishi_soft.modules.m01_master_list.reader import ML_COLUMNS, read_sheets

DERIVED = ["UID", "CROP_CD", "CROP_NM", "TIMESTAMP"]
OUT_COLUMNS = ML_COLUMNS + DERIVED
log = get_logger(__name__)

Progress = Callable[[int, int, str], None]


def input_files() -> list[Path]:
    root = paths.import_masterlist_dir()
    if not root.exists():
        return []
    files = {f for pat in paths.import_patterns("masterlist") for f in root.rglob(pat)}
    return sorted(f for f in files if f.is_file() and not f.name.startswith("~$"))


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
    sheet_rows, frames = [], []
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
            rep.error("no sheet with a Master List header (YEAR, SEASONCODE, CROPCODE)", FILE=rel)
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
    rep.summary["Sheets read"] = pd.DataFrame(sheet_rows).fillna("")
    good = [d for d in frames if not d.empty]
    if not good:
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
    compare = [c for c in OUT_COLUMNS if c != "TIMESTAMP"]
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
        new["TIMESTAMP"] = [old_ts[u] if keep else now for u, keep in zip(new["UID"], unchanged)]
        is_new = [u not in old_ts for u in new["UID"]]
        merged = new if old.empty else pd.concat([old[~old["UID"].isin(set(new["UID"]))], new],
                                                 ignore_index=True)
        merged = merged.sort_values(["SEASONCODE", "SAMPLE", "CROPCODE", "DISTRICT", "SELORDER", "EXPT"])
        repo.save(merged[OUT_COLUMNS], path)
        out.append({"STATE": state, "YEAR": year, "NEW": sum(is_new), "UPDATED": len(new) - sum(unchanged) - sum(is_new),
                    "UNCHANGED": sum(unchanged), "TOTAL_IN_FILE": len(merged), "FILE": str(path)})
    return pd.DataFrame(out)
