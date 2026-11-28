"""Module 4 — Generate NR (README §6, Module 4)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.codes import strip_zeros
from krishi_soft.modules.m03_control_register.service import build_cr_rc7, for_season, seasons  # noqa: F401

# sort order (as specified) and output columns (names placed next to their codes)
CENTRAL_SORT = ["SEASONCODE", "RONAME", "CROPCODE", "DISTRICT", "SELORDER", "EXPT"]
STATE_SORT = ["SEASONCODE", "CROPCODE", "DISTRICT", "SELORDER", "EXPT"]
CENTRAL_COLUMNS = ["SEASONCODE", "RONAME", "CROPCODE", "CROP_NM", "DISTRICT", "DISTRICTNAME", "SELORDER", "EXPT"]
STATE_COLUMNS = ["SEASONCODE", "CROPCODE", "CROP_NM", "DISTRICT", "DISTRICTNAME", "SELORDER", "EXPT"]


@dataclass
class NRResult:
    central: pd.DataFrame
    state: pd.DataFrame
    folder: Path


def _sort_key(col: pd.Series) -> pd.Series:
    """Numeric codes sort as numbers, names as text."""
    n = pd.to_numeric(col, errors="coerce")
    return n if n.notna().all() else col


def _with_names(nr: pd.DataFrame, crops: lookups.CropInfo) -> pd.DataFrame:
    """CROP_NM looked up now in crop_info.csv (STATE + SEASONCODE + CROPCODE); DISTRICTNAME from the Master List."""
    nr = nr.copy()
    nr["CROP_NM"] = [crops.name(lookups.crop_key(s, se, c))
                     for s, se, c in zip(nr["STATE"], nr["SEASONCODE"], nr["CROPCODE"])]
    if "DISTRICTNAME" not in nr.columns:
        nr["DISTRICTNAME"] = ""
    return nr


def nr_lists(joined: pd.DataFrame, crops: lookups.CropInfo | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Not-received rows (blank RC, README F5), split on the Master List's SAMPLE."""
    crops = lookups.load_crop_info() if crops is None else crops
    nr = _with_names(joined[joined["RC"].str.strip() == ""], crops)
    sample = nr["SAMPLE"].map(strip_zeros)
    central = nr.loc[sample == "1"].sort_values(CENTRAL_SORT, key=_sort_key)[CENTRAL_COLUMNS]
    state = nr.loc[sample == "2"].sort_values(STATE_SORT, key=_sort_key)[STATE_COLUMNS]
    return central.reset_index(drop=True), state.reset_index(drop=True)


def generate(state: str, year: str, today: date | None = None, season: str | None = None) -> NRResult:
    """NR lists of one season (Master List SEASONCODE, leading zeros ignored) or, with season=None, all seasons.
    One season is saved under <date>/Season_<code>/, all seasons directly under <date>/."""
    today = today or date.today()
    season = strip_zeros(season) if season else None
    central, st = nr_lists(for_season(build_cr_rc7(state, year), season))
    repo.save(central, paths.central_nr_file(state, year, today, season))
    repo.save(st, paths.state_nr_file(state, year, today, season))
    return NRResult(central, st, paths.nr_dir(state, year, today, season))
