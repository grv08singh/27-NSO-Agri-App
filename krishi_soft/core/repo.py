"""Loading the artifacts other modules produced (cached on path + modification time)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from krishi_soft.core import paths
from krishi_soft.core.csv_store import read_csv_str, write_csv_atomic

RC7 = "Sch20RC7"
BLOCK_TABLES = ["Sch20Block1", "Sch20Block2", "Sch20Block3", "Sch20Block3p1", "Sch20Block4",
                "Sch20Block5p1", "Sch20Block5p2", "Sch20Block5p3", "Sch20Block6", "Sch20Block7",
                "Sch20Block8P1", "Sch20Block8P2", "Sch20Block9P1", "Sch20Block9P2", "Sch20Block10",
                "Sch20Block12"]
ALL_TABLES = [RC7] + BLOCK_TABLES

_cache: dict[Path, tuple[float, pd.DataFrame]] = {}


def load_cached(path: Path) -> pd.DataFrame:
    """A copy of the CSV (all strings); re-read when the file changes."""
    path = Path(path)
    if not path.exists():
        _cache.pop(path, None)
        return pd.DataFrame()
    mtime = path.stat().st_mtime
    hit = _cache.get(path)
    if hit is None or hit[0] != mtime:
        hit = (mtime, read_csv_str(path))
        _cache[path] = hit
    return hit[1].copy()


def save(df: pd.DataFrame, path: Path) -> Path:
    write_csv_atomic(df, path)
    _cache.pop(Path(path), None)
    return path


# ---------------------------------------------------------------- master list
def masterlist_years() -> list[str]:
    root = paths.masterlist_root()
    if not root.exists():
        return []
    rx = paths.masterlist_year_regex()
    years = {m.group("year") for f in root.glob(paths.masterlist_glob()) if (m := rx.match(f.name))}
    return sorted(years)


def states_with_masterlist(year: str) -> list[str]:
    root = paths.masterlist_root()
    if not root.exists() or not year:
        return []
    return sorted(d.name for d in root.iterdir() if d.is_dir() and paths.masterlist_file(d.name, year).exists())


def load_masterlist(state: str, year: str) -> pd.DataFrame:
    return load_cached(paths.masterlist_file(state, year))


# ---------------------------------------------------------------- schedules
def schedule_table_file(state: str, year: str, table: str, stage: str = "imported") -> Path:
    base = paths.schedules_dir(state, year) if stage == "imported" else paths.validated_dir(state, year)
    return base / f"{table}.csv"


def load_table(state: str, year: str, table: str, stage: str = "imported") -> pd.DataFrame:
    return load_cached(schedule_table_file(state, year, table, stage))


def load_rc7(state: str, year: str, stage: str = "imported") -> pd.DataFrame:
    return load_table(state, year, RC7, stage)


def load_all_tables(state: str, year: str, stage: str = "imported") -> dict[str, pd.DataFrame]:
    return {t: load_table(state, year, t, stage) for t in ALL_TABLES}
