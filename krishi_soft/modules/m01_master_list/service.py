"""Module 1 — Import Master List (README §6, Module 1)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

import pandas as pd

from krishi_soft.core import inbox, lookups, paths, repo
from krishi_soft.core.codes import clean, code_eq, crop4, crop_cd, name_key, pad, strip_zeros
from krishi_soft.core.csv_store import write_csv_atomic
from krishi_soft.core.log import get_logger
from krishi_soft.core.report import RunReport
from krishi_soft.core.uid import ML_PARTS, invalid_parts, missing_parts, ml_uid, state_from_exptid
from krishi_soft.core.years import normalize_label, year_from_filename
from krishi_soft.modules.m01_master_list import checks
from krishi_soft.modules.m01_master_list.reader import ML_COLUMNS, read_sheets

DERIVED = ["UID", "CROP_CD", "CROP_NM", "TIMESTAMP"]
VILLAGE = ["VILL_LGD", "VILL_NM"]          # filled by Module 2 from the schedules (Block 1) — kept on re-import
DIST_LGD = lookups.DIST_LGD                # district LGD code from district_info.csv (F41)
OUT_COLUMNS = ML_COLUMNS + DERIVED + [DIST_LGD] + VILLAGE      # last three: DIST_LGD, VILL_LGD, VILL_NM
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
    d = sheet.data.reindex(columns=ML_COLUMNS + [DIST_LGD], fill_value="")    # DIST_LGD: optional in the file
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
            d["_FILE"], d["_SHEET"] = rel, s.name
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
    _update_district_info(allrows, rep)
    allrows = _check_district_values(allrows, rep)
    rep.summary["Saved"] = _save(allrows, state_info)
    _report_missing_dist_lgd(allrows, rep)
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


def _update_district_info(rows: pd.DataFrame, rep: RunReport) -> None:
    """district_info.csv: one row per STATE + DIST; warn when a value of a new district is spelt differently."""
    name = paths.district_info_file().name
    try:
        upd = lookups.add_missing_districts(rows)
    except ValueError as e:                                  # earlier layout: not touched (README §4.4)
        rep.error(str(e))
        return
    _report_info_update(upd, name, "districts", lookups.DISTRICT_KEY, rep)
    for c in upd.conflicts:
        rep.warning(f"STATE {c['STATE']}, {c['LEVEL']}: {c['COLUMN']} differs in the Master Lists "
                    f"({c['USED']} / {c['ALSO']}) — {name} uses '{c['USED']}'")


# Master List column -> district_info.csv column compared row by row (owner, 2026-12-02; README Module 1 step 5, F43)
DISTRICT_CHECK = {ml: info for info, ml in lookups.DISTRICT_INFO_FROM_ML.items() if ml not in ("STATE", "DISTRICT")}
_CODE_CHECK = {"STATE", "DISTRICT", "ROCODE", "SROCODE"}            # compared as codes ('092' = '92')


def district_mismatches(rows: pd.DataFrame, info: pd.DataFrame) -> list[dict]:
    """Cells of Master List rows that differ from their district in district_info.csv (lookups.load_district_info).

    The district: the one with the row's DIST_LGD when the row has a code that one district has (then STATE and
    DISTRICT are compared too), else the one with the row's STATE + DISTRICT (then a row's DIST_LGD must equal the
    district's code, when it has one). Names are compared with codes.name_key (case, spaces, invisible
    characters), codes ignoring leading zeros; a blank cell is not compared (the Master List checks report it).
    Returns dicts: index (of rows), COLUMN, VALUE, EXPECTED, BY ('DIST_LGD 573' / 'STATE 33 DISTRICT 05').
    """
    recs = info.to_dict("records")
    by_key = {(r["STATE"], r["DIST"]): r for r in recs}
    lgd_count = info[DIST_LGD][info[DIST_LGD] != ""].value_counts()
    by_lgd = {r[DIST_LGD]: r for r in recs if r[DIST_LGD] and lgd_count[r[DIST_LGD]] == 1}   # one district only
    out = []
    for idx, r in zip(rows.index, rows.to_dict("records")):
        st, dist, lgd = pad(r.get("STATE", ""), 2), pad(r.get("DISTRICT", ""), 2), clean(r.get(DIST_LGD, ""))
        if lgd in by_lgd:
            ref, by = by_lgd[lgd], f"DIST_LGD {lgd}"
            pairs = {"STATE": "STATE", "DISTRICT": "DIST", **DISTRICT_CHECK}
        else:
            ref, by = by_key.get((st, dist)), f"STATE {st} DISTRICT {dist}"
            pairs = {DIST_LGD: DIST_LGD, **DISTRICT_CHECK} if lgd else DISTRICT_CHECK
        if ref is None:                                       # not in the file (it could not be updated)
            continue
        for col, icol in pairs.items():
            have, want = clean(r.get(col, "")), ref[icol]
            if not have or not want:
                continue
            same = code_eq(have, want) if col in _CODE_CHECK else (have == want if col == DIST_LGD
                                                                    else name_key(have) == name_key(want))
            if not same:
                out.append({"index": idx, "COLUMN": col, "VALUE": have, "EXPECTED": want, "BY": by})
    return out


def _check_district_values(rows: pd.DataFrame, rep: RunReport) -> pd.DataFrame:
    """Rows whose district columns agree with district_info.csv; a row with any difference is not imported and each
    differing cell is an ERROR (Import_ML_errors.csv)."""
    info = lookups.load_district_info()
    if info is None:                                          # missing / earlier layout: already an ERROR
        return rows
    name = paths.district_info_file().name
    found = district_mismatches(rows, info)
    for m in found:
        r = rows.loc[m["index"]]
        rep.error(f"{m['COLUMN']} '{m['VALUE']}' does not match {name} ('{m['EXPECTED']}' for {m['BY']}) "
                  "— row not imported", FILE=r["_FILE"], SHEET=r["_SHEET"], ROW=r["_ROW"], COLUMN=m["COLUMN"],
                  VALUE=m["VALUE"], STATE_CODE=r["STATE"], YEAR=r["YEAR"])
    bad = {m["index"] for m in found}
    if bad:
        rep.messages.append(f"{len(bad)} row(s) not imported: district columns differ from {name} "
                            "(listed in Import_ML_errors.csv)")
    return rows.drop(index=list(bad))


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


def _report_missing_dist_lgd(rows: pd.DataFrame, rep: RunReport) -> None:
    """A warning per state for districts of the import without a DIST_LGD, in district_info.csv or the file."""
    lgd = lookups.district_lgd()
    keys = {(pad(s, 2), pad(d, 2)) for s, d, own in zip(rows["STATE"], rows["DISTRICT"], rows[DIST_LGD])
            if not clean(own)}
    missing = sorted(k for k in keys if k not in lgd)
    for state, g in pd.DataFrame(missing, columns=lookups.DISTRICT_KEY).groupby("STATE"):
        rep.warning(f"STATE {state}: no DIST_LGD in {paths.district_info_file().name} for district(s) "
                    f"{', '.join(g['DIST'])} — DIST_LGD blank (type it in that file, or run "
                    "tools/add_district_lgd.py)")


def _save(rows: pd.DataFrame, state_info: pd.DataFrame) -> pd.DataFrame:
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    names = dict(zip(state_info["STATE"], state_info["STATENAME"]))
    out = []
    compare = [c for c in OUT_COLUMNS if c not in ["TIMESTAMP", DIST_LGD] + VILLAGE]   # look-ups: no new TIMESTAMP
    lgd = lookups.district_lgd()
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
        # district_info's code; the row's own (from its file) only where district_info has none — a row whose
        # code differs from district_info's was not imported (district_mismatches)
        merged[DIST_LGD] = [lgd.get((pad(s, 2), pad(d, 2))) or clean(own)
                            for s, d, own in zip(merged["STATE"], merged["DISTRICT"], merged[DIST_LGD])]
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



# ---------------------------------------------------------------- Home: counts and delete (owner, 2026-12-04, F47)
def masterlist_counts(year: str) -> dict[str, int]:
    """For the Home cards: states (rows of state_info.csv), states with a Master List for the year, and experiments
    = rows of every Master List imported (all states, all years)."""
    files = sorted(paths.masterlist_root().glob(paths.masterlist_glob())) if paths.masterlist_root().exists() else []
    return {"states": len(lookups.load_state_info()),
            "with_ml": len(repo.states_with_masterlist(year)) if year else 0,
            "experiments": sum(len(repo.load_cached(f)) for f in files)}


def delete_master_lists(states: list[str], year: str) -> list[Path]:
    """Delete <State>/ML_<year>.csv of each state (the state folder too when nothing is left in it). Schedules,
    estimates and reports of the state are kept. Returns the files deleted."""
    removed = []
    for state in states:
        f = paths.masterlist_file(state, year)
        if not f.exists():
            continue
        f.unlink()
        repo._cache.pop(f, None)
        removed.append(f)
        log.info("Master List deleted: %s", f)
        try:
            f.parent.rmdir()                       # only when empty
        except OSError:
            pass
    return removed
