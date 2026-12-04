"""Module 2 — Import Schedules (README §6, Module 2)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

import pandas as pd

from krishi_soft.core import inbox, lookups, paths, repo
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
    """Schedule files waiting in the drop folder (not the ones already imported: core/inbox)."""
    return inbox.waiting(paths.import_schedules_dir(), paths.import_patterns("schedule"))


def imported_schedules(state: str, year: str) -> pd.DataFrame:
    """Sch20RC7 of the State + Year as imported (shown on arrival at Module 2, F47); newest TIMESTAMP first."""
    df = repo.load_rc7(state, year)
    if df.empty or "TIMESTAMP" not in df.columns:
        return df
    return df.sort_values("TIMESTAMP", ascending=False, kind="stable").reset_index(drop=True)


def last_import(df: pd.DataFrame) -> str:
    """The newest TIMESTAMP of the rows ('' when none)."""
    if df.empty or "TIMESTAMP" not in df.columns:
        return ""
    stamps = [clean(t) for t in df["TIMESTAMP"] if clean(t)]
    return max(stamps) if stamps else ""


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
    file_groups: dict[Path, set[tuple[str, str]]] = {}       # file read -> its (state code, year) groups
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
        file_groups[f] = set(zip(rc7["_STATE"], rc7["_YEAR"]))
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
    saved: set[tuple[str, str]] = set()
    rep.summary["Saved"] = _save(collected, now, rep, saved)
    _move_imported([f for f, groups in file_groups.items() if groups <= saved], rep)
    if not rep.summary["Saved"].empty:
        rep.summary["Village names in the Master List"] = pd.DataFrame(
            [fill_villages(r["STATE"], r["YEAR"]) for r in rep.summary["Saved"].to_dict("records")])
    rep.save_issues("schedule_import_errors")
    log.info("Schedule import: %s files, %s issues", len(files), len(rep.issues))
    return rep


def _move_imported(files: list[Path], rep: RunReport) -> None:
    """Files whose schedules were all saved go to the drop folder's processed sub-folder (not imported again).
    A file that could not be read, or with schedules of a state / year without a Master List, stays."""
    if not files:
        return
    root = paths.import_schedules_dir()
    moved, problems = inbox.move_processed(files, root)
    for p in problems:
        rep.warning(p)
    if moved:
        rep.messages.append(f"{len(moved)} imported file(s) moved to {paths.processed_dir(root)} (not imported again)")


def _save(collected: dict[str, list[pd.DataFrame]], now: str, rep: RunReport,
          saved: set[tuple[str, str]] | None = None) -> pd.DataFrame:
    """Write each (state, year) of the schedules read; the groups written are added to `saved`."""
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
        if saved is not None:
            saved.add((code, year))
    df = pd.DataFrame(out)
    counts = [c for c in df.columns if c not in ("STATE", "YEAR")]
    df[counts] = df[counts].fillna(0).astype(int)
    return df


# ---------------------------------------------------------------- Master List VILL_NM / VILL_LGD
BLOCK1 = "Sch20Block1"
_lgd_cache: dict = {}


def _norm(name: str) -> str:
    return " ".join(clean(name).upper().replace(".", " ").split())


def _lgd_lookup(state_code: str) -> dict[tuple[str, str], str]:
    """(DISTRICT, village name) -> LGD code for one state; names found more than once are left out."""
    path = paths.lgd_villages_file()
    if not path.exists():
        return {}
    key = (str(path), path.stat().st_mtime)
    if _lgd_cache.get("key") != key:
        _lgd_cache.clear()
        _lgd_cache["key"] = key
        _lgd_cache["df"] = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig",
                                       compression="gzip")
    df = _lgd_cache["df"]
    df = df[df["STATE"] == state_code]
    out: dict[tuple[str, str], set] = {}
    for d, v, code in zip(df["DISTRICT"], df["VILL_NM"].map(_norm), df["VILL_LGD"]):
        out.setdefault((d, v), set()).add(code)
    return {k: next(iter(s)) for k, s in out.items() if len(s) == 1}


def fill_villages(state: str, year: str) -> dict:
    """Master List VILL_NM = the village of the schedule (Block 1: the original village ORGVILL when the plot was
    substituted, else the surveyed village SURVVILL); VILL_LGD = its LGD code when the name is found exactly once
    in the state + district of lgd_villages.csv.gz. Rows without a Block 1 keep what they had."""
    path = paths.masterlist_file(state, year)
    ml = repo.load_cached(path)
    b1 = repo.load_table(state, year, BLOCK1)
    if ml.empty:
        return {"STATE": state, "YEAR": year, "EXPERIMENTS": 0, "VILL_NM": 0, "VILL_LGD": 0}
    ml = ml.copy()
    for c in ("VILL_NM", "VILL_LGD"):
        if c not in ml.columns:
            ml[c] = ""
    if not b1.empty:
        b1 = b1.drop_duplicates("UID", keep="last")
        org = b1["ORGVILL"].map(clean) if "ORGVILL" in b1.columns else pd.Series("", index=b1.index)
        surv = b1["SURVVILL"].map(clean) if "SURVVILL" in b1.columns else pd.Series("", index=b1.index)
        names = dict(zip(b1["UID"], [o or s for o, s in zip(org, surv)]))
        has = ml["UID"].isin(names)
        ml.loc[has, "VILL_NM"] = ml.loc[has, "UID"].map(names)
    code = pad(ml["STATE"].mode().iat[0], 2) if (ml["STATE"] != "").any() else ""
    lgd = _lgd_lookup(code)
    ml["VILL_LGD"] = [lgd.get((pad(d, 2), _norm(v)), "") if v else ""
                      for d, v in zip(ml["DISTRICT"], ml["VILL_NM"])]
    repo.save(ml, path)
    return {"STATE": state, "YEAR": year, "EXPERIMENTS": len(ml), "VILL_NM": int((ml["VILL_NM"] != "").sum()),
            "VILL_LGD": int((ml["VILL_LGD"] != "").sum()),
            "NOTE": "" if paths.lgd_villages_file().exists() else
            f"{paths.lgd_villages_file().name} not found — run tools/make_lgd_villages.py"}

