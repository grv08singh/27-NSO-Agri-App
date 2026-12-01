"""Module 3 — Control Register (README §6, Module 3).

build_cr_rc7() is also used by Module 4.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from krishi_soft.core import paths, repo
from krishi_soft.core.codes import strip_zeros

MEASURES = ["Plan", "Received", "Harvested", "Harvest%", "Missed", "Lost", "Rejected", "NR"]
NEEDED_RC7 = ["RC", "STAGIN", "REJ"]


class NoMasterList(Exception):
    pass


def build_cr_rc7(state: str, year: str) -> pd.DataFrame:
    """Master List LEFT JOIN Sch20RC7 on UID; saved as CR_RC7.csv. RC7 columns clashing with ML get 'RC7_'."""
    ml = repo.load_masterlist(state, year)
    if ml.empty:
        raise NoMasterList(f"No Master List for {state} {year}")
    rc7 = repo.load_rc7(state, year)
    if rc7.empty:
        rc7 = pd.DataFrame(columns=["UID"] + NEEDED_RC7)
    right = rc7.drop_duplicates("UID", keep="last")
    right = right.rename(columns={c: f"RC7_{c}" for c in right.columns if c != "UID" and c in ml.columns})
    joined = ml.merge(right, on="UID", how="left").fillna("")
    for c in NEEDED_RC7:
        if c not in joined.columns:
            joined[c] = ""
    repo.save(joined, paths.control_register_file(state, year))
    return joined


def harvest_pct(harvested: int, plan: int) -> str:
    """Harvested * 100 / Plan, 2 decimals as text ('91.72'); blank when nothing is planned."""
    return f"{harvested * 100 / plan:.2f}" if plan else ""


def _measures(g: pd.DataFrame) -> dict:
    stagin = g["STAGIN"].map(strip_zeros)
    plan, received = len(g), int((g["RC"].str.strip() != "").sum())
    harvested = int((stagin == "1").sum())
    return {"Plan": plan, "Received": received, "Harvested": harvested,
            "Missed": int((stagin == "2").sum()), "Lost": int((stagin == "3").sum()),
            "Rejected": int((g["REJ"].map(strip_zeros) == "1").sum()), "NR": plan - received,
            "Harvest%": harvest_pct(harvested, plan)}


def seasons(state: str, year: str) -> list[tuple[str, str]]:
    """(SEASONCODE, SEASONNAME) of every season in the state's Master List, in code order."""
    ml = repo.load_masterlist(state, year)
    if ml.empty:
        return []
    s = ml[["SEASONCODE", "SEASONNAME"]].copy()
    s["SEASONCODE"] = s["SEASONCODE"].map(strip_zeros)
    s = s[s["SEASONCODE"] != ""].drop_duplicates("SEASONCODE")
    s = s.assign(_n=pd.to_numeric(s["SEASONCODE"], errors="coerce")).sort_values(["_n", "SEASONCODE"])
    return list(zip(s["SEASONCODE"], s["SEASONNAME"].str.strip()))


def for_season(joined: pd.DataFrame, season: str | None) -> pd.DataFrame:
    """Rows of one season (Master List SEASONCODE, leading zeros ignored); None = all seasons."""
    if not season:
        return joined
    return joined[joined["SEASONCODE"].map(strip_zeros) == strip_zeros(season)]


def central_summary(joined: pd.DataFrame, season: str | None = None) -> pd.DataFrame:
    """SAMPLE 1, grouped by RO, with a TOTAL row. Filter on the Master List's SAMPLE (README F4)."""
    joined = for_season(joined, season)
    c = joined[joined["SAMPLE"].map(strip_zeros) == "1"]
    rows = [{"ROCODE": code, "RONAME": name, **_measures(g)}
            for (code, name), g in c.groupby(["ROCODE", "RONAME"], sort=True)]
    rows.append({"ROCODE": "", "RONAME": "TOTAL", **_measures(c)})
    return pd.DataFrame(rows, columns=["ROCODE", "RONAME"] + MEASURES)


def state_summary(joined: pd.DataFrame, season: str | None = None) -> pd.DataFrame:
    joined = for_season(joined, season)
    s = joined[joined["SAMPLE"].map(strip_zeros) == "2"]
    return pd.DataFrame([{"SAMPLE": "State", **_measures(s)}], columns=["SAMPLE"] + MEASURES)


def crop_summary(joined: pd.DataFrame, sample: str, season: str | None = None) -> pd.DataFrame:
    """One row per crop (CROPCODE + name) of one sample (1 Central, 2 State), with a TOTAL row.

    The name is the Master List CROPNAME (tells irrigated / unirrigated apart: JOWAR_UI, JOWAR_IR),
    else CROP_NM from crop_info.csv.
    """
    joined = for_season(joined, season)
    g_all = joined[joined["SAMPLE"].map(strip_zeros) == sample]
    rows = []
    for code, g in g_all.groupby("CROPCODE", sort=True):
        names = [n for n in list(g.get("CROPNAME", [])) + list(g.get("CROP_NM", [])) if str(n).strip()]
        rows.append({"CROPCODE": code, "CROPNAME": names[0] if names else "", **_measures(g)})
    rows.append({"CROPCODE": "", "CROPNAME": "TOTAL", **_measures(g_all)})
    return pd.DataFrame(rows, columns=["CROPCODE", "CROPNAME"] + MEASURES)


@dataclass
class ControlRegister:
    joined: pd.DataFrame          # all seasons (as saved in CR_RC7.csv)
    file: str
    saved: list = field(default_factory=list)      # the per-season tables written by save_tables

    def central(self, season: str | None = None) -> pd.DataFrame:
        return central_summary(self.joined, season)

    def state(self, season: str | None = None) -> pd.DataFrame:
        return state_summary(self.joined, season)

    def central_by_crop(self, season: str | None = None) -> pd.DataFrame:
        return crop_summary(self.joined, "1", season)

    def state_by_crop(self, season: str | None = None) -> pd.DataFrame:
        return crop_summary(self.joined, "2", season)


def generate(state: str, year: str, view: str | None = None, season: str | None = None) -> ControlRegister:
    """Build and save CR_RC7.csv (all seasons); with view 'ro' / 'crop' also the tables of that view for the season
    selected on screen (save_tables; season None = every season)."""
    joined = build_cr_rc7(state, year)
    cr = ControlRegister(joined, str(paths.control_register_file(state, year)))
    if view:
        cr.saved = save_tables(cr, state, year, view, season)
    return cr


def sample_tables(cr: ControlRegister, view: str, season: str | None) -> list[tuple[str, pd.DataFrame]]:
    """The screen's two tables of one season: [("Central", ...), ("State", ...)] of the view."""
    if view == "crop":
        return [("Central", cr.central_by_crop(season)), ("State", cr.state_by_crop(season))]
    return [("Central", cr.central(season)), ("State", cr.state(season))]


def save_tables(cr: ControlRegister, state: str, year: str, view: str, season: str | None = None) -> list:
    """For the given season (None: every season), one CSV per sample next to CR_RC7.csv — the tables shown on screen:
    <Season Nm>_<Sample>_CR.csv (view 'ro') or <Season Nm>_<Sample>_CropWise_CR.csv (view 'crop'), e.g.
    KHARIF_Central_CR.csv, KHARIF_State_CropWise_CR.csv (README §8 F29)."""
    out = []
    for code, name in seasons(state, year):
        if season and strip_zeros(code) != strip_zeros(season):
            continue
        for sample, table in sample_tables(cr, view, code):
            path = paths.control_register_summary_file(state, year, view, name or code, sample)
            repo.save(table, path)
            out.append(path)
    return out


def load_saved(state: str, year: str, view: str, season_name: str) -> dict[str, pd.DataFrame] | None:
    """The tables of one season saved by save_tables ({"Central": ..., "State": ...}); None unless both files of the
    view exist. The page shows them on arrival instead of building the register again."""
    out = {}
    for sample in ("Central", "State"):
        path = paths.control_register_summary_file(state, year, view, season_name, sample)
        if not path.exists():
            return None
        out[sample] = repo.load_cached(path)
    return out


def saved_on(state: str, year: str, view: str, season_name: str):
    """When the view's Central table of the season was saved (datetime), or None."""
    from datetime import datetime
    path = paths.control_register_summary_file(state, year, view, season_name, "Central")
    return datetime.fromtimestamp(path.stat().st_mtime) if path.exists() else None
