"""Module 4 — Generate NR (README §6, Module 4)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.codes import crop_cd, strip_zeros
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
    saved: list = field(default_factory=list)       # the per-crop CSVs written (lists with rows only)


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


def crop_options(state: str, year: str, season: str | None = None) -> list[tuple[str, str]]:
    """(CROP_CD, CROP_NM) of the Master List rows of one season (None: all seasons), by code."""
    ml = for_season(repo.load_masterlist(state, year), season) if state and year else pd.DataFrame()
    if ml.empty or "CROP_CD" not in ml.columns:
        return []
    g = ml[ml["CROP_CD"].map(str.strip) != ""].groupby("CROP_CD")["CROP_NM"].agg(
        lambda s: next((x for x in s if str(x).strip()), ""))
    return sorted(g.items(), key=lambda kv: (len(kv[0]), kv[0]))


def for_crops(joined: pd.DataFrame, crops) -> pd.DataFrame:
    """Rows of the chosen crops (CROP_CD, 2 digits); none chosen = every crop."""
    return joined[joined["CROP_CD"].isin(set(crops))] if crops else joined


def _crop_label(cd: str, *frames: pd.DataFrame) -> str:
    """File-name part of one crop: '03_JOWAR' (CROP_CD + the first CROP_NM found), '00' without a crop code."""
    names = [str(n).strip() for f in frames if "CROP_NM" in f.columns for n in f["CROP_NM"] if str(n).strip()]
    cd = cd.strip() or "00"
    return f"{cd}_{names[0]}" if names else cd


def generate(state: str, year: str, today: date | None = None, season: str | None = None,
             crops=None) -> NRResult:
    """NR lists of one season (Master List SEASONCODE, leading zeros ignored) or, with season=None, all seasons;
    of the chosen crops (CROP_CD) or, with none, all crops. Saved one CSV per crop and sample
    (Central_NR_03_JOWAR.csv, State_NR_03_JOWAR.csv), whatever number of crops was chosen; a list without rows is
    not saved (an earlier file of that crop the same day is removed). One season is saved under
    <date>/Season_<code>/, all seasons directly under <date>/ (README §8 F30)."""
    today = today or date.today()
    season = strip_zeros(season) if season else None
    crops = sorted(set(crops or []))
    joined = for_crops(for_season(build_cr_rc7(state, year), season), crops)
    info = lookups.load_crop_info()
    central, st = nr_lists(joined, info)
    given = joined["CROP_CD"] if "CROP_CD" in joined.columns else pd.Series("", index=joined.index)
    cds = given.where(given.str.strip() != "", joined["CROPCODE"].map(crop_cd))     # CROP_CD, else from CROPCODE
    saved = []
    for cd in sorted(set(cds) | set(crops), key=lambda c: (len(c), c)):
        part = joined[cds == cd]
        c, s = nr_lists(part, info)
        label = _crop_label(cd, part, c, s)
        for df, path in ((c, paths.central_nr_file(state, year, today, season, label)),
                         (s, paths.state_nr_file(state, year, today, season, label))):
            if df.empty:
                path.unlink(missing_ok=True)
            else:
                repo.save(df, path)
                saved.append(path)
    return NRResult(central, st, paths.nr_dir(state, year, today, season), saved)
