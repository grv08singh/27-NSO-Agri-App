"""Module 2 — Import Schedules (README §6, Module 2)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

import pandas as pd

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.codes import clean, pad
from krishi_soft.core.csv_store import replace_groups
from krishi_soft.core.log import get_logger
from krishi_soft.core.report import RunReport
from krishi_soft.core.repo import BLOCK_TABLES, RC7
from krishi_soft.core.uid import RC7_PARTS, cropcode_from_exptid, invalid_parts, ml_uid, schedule_uid
from krishi_soft.core.years import label_from_rc7_yr, normalize_label, uid_token
from krishi_soft.modules.m02_import_schedules.excel_reader import read_excel_schedules
from krishi_soft.modules.m02_import_schedules.mdb_reader import read_mdb

log = get_logger(__name__)
Progress = Callable[[int, int, str], None]


def input_files() -> list[Path]:
    root = paths.import_schedules_dir()
    if not root.exists():
        return []
    files = {f for pat in paths.import_patterns("schedule") for f in root.rglob(pat)}
    return sorted(f for f in files if f.is_file() and not f.name.startswith("~$"))


def _read(f: Path) -> dict[str, pd.DataFrame]:
    if f.suffix.lower() in (".mdb", ".accdb"):
        return read_mdb(f)
    return read_excel_schedules(f)


def _keyed_rc7(rc7: pd.DataFrame, rep: RunReport, rel: str) -> pd.DataFrame:
    """RC7 rows with CROPCODE, UID, _STATE, _YEAR; rows without a valid UID are reported and dropped."""
    rc7 = rc7.copy()
    rc7["CROPCODE"] = rc7["EXPTID"].map(cropcode_from_exptid)
    rc7["UID"] = [schedule_uid(r) for r in rc7.to_dict("records")]
    rc7["_STATE"] = rc7["STAT"].map(lambda v: pad(v, 2))
    rc7["_YEAR"] = rc7["YR"].map(label_from_rc7_yr)
    ok = []
    for r in rc7.to_dict("records"):
        problems = invalid_parts(r, RC7_PARTS)
        good = r["UID"] != "" and not problems
        if not good:
            rep.error(f"Sch20RC7 row has no valid UID ({'; '.join(problems) or 'a UID part is blank'})"
                      " — not imported", FILE=rel, TABLE=RC7, EXPTID=r.get("EXPTID", ""))
        ok.append(good)
    rc7 = rc7[ok].copy()
    # stored YR = end year of the agricultural year (owner rule): 2025 (2025-26) -> 2026, for every year.
    # UID and folder were already worked out from the original (start-year) YR above.
    rc7["YR"] = rc7["_YEAR"].map(uid_token)
    return rc7


def _exptid_keys(rc7: pd.DataFrame, tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """EXPTID -> UID, _STATE, _YEAR: from RC7, else from the .mdb's EXPTMASTER (README F7)."""
    keys = rc7[["EXPTID", "UID", "_STATE", "_YEAR"]]
    em = tables.get("EXPTMASTER")
    if em is not None and not em.empty:
        em = em[~em["EXPTID"].isin(set(keys["EXPTID"]))].copy()
        em["UID"] = [ml_uid(r) for r in em.to_dict("records")]
        em["_STATE"] = em["STATE"].map(lambda v: pad(v, 2))
        em["_YEAR"] = em["YEAR"].map(normalize_label)
        keys = pd.concat([keys, em.loc[em["UID"] != "", ["EXPTID", "UID", "_STATE", "_YEAR"]]], ignore_index=True)
    return keys.drop_duplicates("EXPTID")


def import_schedules(progress: Progress | None = None) -> RunReport:
    rep = RunReport("Import Schedules")
    files = input_files()
    if not files:
        rep.error(f"no schedule files found in {paths.import_schedules_dir()}")
        return rep
    root = paths.import_schedules_dir()
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    collected: dict[str, list[pd.DataFrame]] = {t: [] for t in [RC7] + BLOCK_TABLES}
    file_rows = []
    for i, f in enumerate(files, 1):
        rel = str(f.relative_to(root))
        if progress:
            progress(i, len(files), rel)
        try:
            tables = _read(f)
        except NotImplementedError as e:
            rep.error(str(e), FILE=rel)
            continue
        except Exception as e:
            rep.error(f"cannot read file: {e}", FILE=rel)
            continue
        if RC7 not in tables:
            rep.error("table Sch20RC7 not found — file not imported", FILE=rel)
            continue
        rc7 = _keyed_rc7(tables[RC7], rep, rel)
        keys = _exptid_keys(rc7, tables)
        collected[RC7].append(rc7)
        counts = {"FILE": rel, RC7: len(rc7)}
        for t in BLOCK_TABLES:
            b = tables.get(t)
            if b is None or b.empty:
                counts[t] = 0
                continue
            b = b.merge(keys, on="EXPTID", how="left").fillna({"UID": "", "_STATE": "", "_YEAR": ""})
            orphans = b[b["UID"] == ""]
            if len(orphans):
                rep.error(f"{len(orphans)} rows whose EXPTID is not in Sch20RC7 or EXPTMASTER — not imported",
                          FILE=rel, TABLE=t, EXPTID=", ".join(sorted(set(orphans["EXPTID"]))[:10]))
            b = b[b["UID"] != ""]
            collected[t].append(b)
            counts[t] = len(b)
        file_rows.append(counts)
    rep.summary["Rows read per file"] = pd.DataFrame(file_rows).fillna(0)
    rep.summary["Saved"] = _save(collected, now, rep)
    rep.save_issues("schedule_import_errors")
    log.info("Schedule import: %s files, %s issues", len(files), len(rep.issues))
    return rep


def _save(collected: dict[str, list[pd.DataFrame]], now: str, rep: RunReport) -> pd.DataFrame:
    frames = {t: pd.concat(v, ignore_index=True) for t, v in collected.items() if v}
    if RC7 not in frames or frames[RC7].empty:
        return pd.DataFrame()
    info = lookups.ensure_states({})
    names = dict(zip(info["STATE"], info["STATENAME"]))
    out = []
    groups = frames[RC7][["_STATE", "_YEAR"]].drop_duplicates().itertuples(index=False)
    for code, year in sorted(groups):
        state = names.get(code)
        if not state:
            rep.error(f"state code {code} is not in state_info.csv (import its Master List first) — "
                      "schedules not imported", YEAR=year)
            continue
        ml = repo.load_masterlist(state, year)
        if ml.empty:
            n = int(((frames[RC7]["_STATE"] == code) & (frames[RC7]["_YEAR"] == year)).sum())
            rep.error(f"{n} schedules of {state} for {year or 'an unreadable year'}, which has no Master List "
                      "— not imported", YEAR=year)
            continue
        row = {"STATE": state, "YEAR": year}
        for t, df in frames.items():
            part = df[(df["_STATE"] == code) & (df["_YEAR"] == year)].drop(columns=["_STATE", "_YEAR"])
            if part.empty:
                continue
            part = part.drop_duplicates() if t != RC7 else part.drop_duplicates("UID", keep="last")
            part = part.assign(TIMESTAMP=now)
            path = repo.schedule_table_file(state, year, t)
            repo.save(replace_groups(repo.load_cached(path), part), path)
            row[t] = len(part)
            if t == RC7:
                extra = part[~part["UID"].isin(set(ml["UID"]))]
                if len(extra):
                    rep.warning(f"{len(extra)} schedules not in the Master List of {state} {year}",
                                YEAR=year, EXPTID=", ".join(extra["EXPTID"].head(10)))
        out.append(row)
    df = pd.DataFrame(out)
    counts = [c for c in df.columns if c not in ("STATE", "YEAR")]
    df[counts] = df[counts].fillna(0).astype(int)
    return df
