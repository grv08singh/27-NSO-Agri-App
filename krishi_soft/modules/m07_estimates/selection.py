"""What the user picks on the Module 7 pages: season, sample(s), crop code(s) — and the rules on them."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from krishi_soft.core import lookups, repo
from krishi_soft.core.codes import clean, crop4, crop_cd, pad, strip_zeros

SAMPLE_NAMES = {"1": "Central", "2": "State"}
SAMPLE_TAGS = {"1": "C", "2": "S"}
KERALA = "32"


@dataclass(frozen=True)
class Selection:
    season: str                      # SEASONCODE, zero-stripped
    season_name: str                 # Master List SEASONNAME (output folder name)
    samples: tuple[str, ...]         # zero-stripped SAMPLE codes, sorted
    crops: tuple[str, ...]           # 4-digit CROPCODEs, sorted

    @property
    def crop_cd(self) -> str:
        return crop_cd(self.crops[0]) if self.crops else ""

    @property
    def samples_key(self) -> str:                    # stored in CSVs: "1", "2", "1,2"
        return ",".join(self.samples)

    @property
    def crops_key(self) -> str:                      # stored in CSVs: "0311", "0311,0312"
        return ",".join(self.crops)

    @property
    def crop_label(self) -> str:                     # file name of the 7.1 workbook: "0311", "0311+0312"
        return "+".join(self.crops)

    @property
    def sample_label(self) -> str:                   # "Central", "State", "Central+State"
        return "+".join(SAMPLE_NAMES.get(s, s) for s in self.samples)

    @property
    def sample_tag(self) -> str:                     # short, for sheet names: "C", "S", "C+S"
        return "+".join(SAMPLE_TAGS.get(s, s) for s in self.samples)


def make_selection(season: str, season_name: str, samples, crops) -> Selection:
    return Selection(strip_zeros(season), clean(season_name),
                     tuple(sorted({strip_zeros(s) for s in samples}, key=lambda s: int(s) if s.isdigit() else 99)),
                     tuple(sorted({crop4(c) for c in crops})))


# ---------------------------------------------------------------- options from the Master List
def _ml(state: str, year: str) -> pd.DataFrame:
    ml = repo.load_masterlist(state, year)
    if ml.empty:
        return ml
    ml = ml.copy()
    ml["_SEASON"] = ml["SEASONCODE"].map(strip_zeros)
    ml["_SAMPLE"] = ml["SAMPLE"].map(strip_zeros)
    ml["_CROP"] = ml["CROPCODE"].map(crop4)
    return ml


def seasons(state: str, year: str) -> list[tuple[str, str]]:
    """(SEASONCODE, SEASONNAME) of the Master List, in code order."""
    from krishi_soft.modules.m03_control_register.service import seasons as _seasons
    return _seasons(state, year)


def samples(state: str, year: str, season: str) -> list[str]:
    ml = _ml(state, year)
    if ml.empty:
        return []
    s = ml.loc[ml["_SEASON"] == strip_zeros(season), "_SAMPLE"]
    return sorted({x for x in s if x}, key=lambda x: int(x) if x.isdigit() else 99)


def crops(state: str, year: str, season: str) -> pd.DataFrame:
    """CROPCODE (4-digit), CROPNAME, CROP_CD, CROP_NM of one season, by code."""
    ml = _ml(state, year)
    cols = ["CROPCODE", "CROPNAME", "CROP_CD", "CROP_NM"]
    if ml.empty:
        return pd.DataFrame(columns=cols)
    m = ml[ml["_SEASON"] == strip_zeros(season)]
    info = lookups.load_crop_info()
    state_code = _state_code(m)
    rows = []
    for code, g in m.groupby("_CROP", sort=True):
        name = g["CROPNAME"].map(clean).mode().iat[0] if len(g) else ""
        nm = info.name(lookups.crop_key(state_code, season, code)) or lookups.default_crop_nm(name)
        rows.append({"CROPCODE": code, "CROPNAME": name, "CROP_CD": crop_cd(code), "CROP_NM": nm})
    return pd.DataFrame(rows, columns=cols)


def crop_groups(state: str, year: str, season: str) -> list[tuple[str, str, list[str]]]:
    """(CROP_CD, CROP_NM, [4-digit codes]) of one season — the crops of 7.2 - 7.4."""
    c = crops(state, year, season)
    out = []
    for cd, g in c.groupby("CROP_CD", sort=True):
        out.append((cd, g["CROP_NM"].mode().iat[0], sorted(g["CROPCODE"])))
    return out


def _state_code(ml: pd.DataFrame) -> str:
    s = ml["STATE"].map(lambda v: pad(v, 2)) if "STATE" in ml.columns else pd.Series(dtype=str)
    s = s[s.str.isdigit()]
    return s.mode().iat[0] if len(s) else ""


def state_code(state: str, year: str) -> str:
    ml = repo.load_masterlist(state, year)
    return _state_code(ml) if not ml.empty else ""


def is_cotton(*names) -> bool:
    """A crop of the cotton estimate (CROP_NM / CROPNAME with COTTON): Module 7 runs for it as a whole from 7.1."""
    return any("COTTON" in clean(n).upper() for n in names)


def cotton_ticks(before: set, ticked: set, cotton: set, codes) -> tuple[set, list | None]:
    """7.1 crop tick boxes -> (codes to tick, codes to show; None = all).
    Cotton: ticking a cotton code ticks every cotton code and hides the other crops; unticking a cotton code unticks
    all cotton and shows every crop again. Other crops: ticking a code shows only the codes of its 2-digit crop
    (CROP_CD), not ticked — the user ticks the ones wanted; nothing ticked shows all (README §8 F32)."""
    if ticked & cotton:
        if (before & cotton) == cotton and (ticked & cotton) != cotton:
            return set(), None
        return set(cotton), [c for c in codes if c in cotton]
    if ticked:
        cds = {crop_cd(c) for c in ticked}
        return set(ticked), [c for c in codes if c not in cotton and crop_cd(c) in cds]
    return set(), None


# ---------------------------------------------------------------- rules
def check(sel: Selection, crop_table: pd.DataFrame, state: str, year: str) -> list[str]:
    """Problems that stop 7.1 (empty list = ok)."""
    errs = []
    if not sel.season:
        errs.append("Select a season.")
    if not sel.samples:
        errs.append("Select at least one sample.")
    if not sel.crops:
        errs.append("Select at least one crop code.")
    if len({crop_cd(c) for c in sel.crops}) > 1:
        errs.append("The selected crop codes must share the same 2-digit crop code (CROP_CD): "
                    + ", ".join(f"{c} → {crop_cd(c)}" for c in sel.crops))
    names = dict(zip(crop_table["CROPCODE"], crop_table["CROPNAME"])) if not crop_table.empty else {}
    nms = dict(zip(crop_table["CROPCODE"], crop_table["CROP_NM"])) if not crop_table.empty else {}
    if any("COTTON" in (names.get(c, "") + " " + nms.get(c, "")).upper() for c in sel.crops):
        errs.append("Cotton is estimated with all its crop codes together: tick a cotton crop code, choose "
                    "2-picking or 4-picking and enter the Ginning Ratio.")
    if state_code(state, year) == KERALA and "WHOLE" in sel.season_name.upper():
        errs.append("Whole-year crops of Kerala follow a different procedure — to be designed and developed later.")
    return errs
