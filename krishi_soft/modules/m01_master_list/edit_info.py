"""Module 1.2 Edit Districts and 1.3 Edit Crops — the rows of one state in district_info.csv / crop_info.csv,
edited one row at a time (README Module 1.2, 1.3; §8 F44). No tkinter here; the pages are in page_edit.py. 1.3 shows
the rows of one state and one season (season_choices; owner, 2026-12-03, F46).

A row is saved only when its key is not used by another row of the whole file:
  district_info.csv: DIST_LGD, and STATE + DIST (2-digit)
  crop_info.csv:     STATE + SEASON + CROPCODE + CROPNAME + CROP_CD + CROP_NM (codes ignoring leading zeros, names
                     with codes.name_key)
The saved row gets TIMESTAMP (YYYY-MM-DD HH:MM:SS; the column is added at the end of the file when missing). The
file keeps its other rows, its column names and order; a new row goes at the end.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from krishi_soft.core import lookups, paths, repo
from krishi_soft.core.codes import clean, crop4, name_key, pad, strip_zeros
from krishi_soft.core.csv_store import read_csv_str, write_csv_atomic

TIMESTAMP = lookups.INFO_TIMESTAMP
ROW = "_ROW"                                   # position of the row in the file (hidden column of the screen table)

DISTRICT_COLUMNS = list(lookups.DISTRICT_INFO_COLUMNS)
DISTRICT_EDITABLE = ["RO", "RO_NM", "RO_HNM", "SRO", "SRO_NM", "SRO_HNM", "DIST_NM", "DIST_HNM"]
DISTRICT_NEW_ROW = ["DIST", lookups.DIST_LGD]  # typed for a new row only (DIST_LGD also where the row has none)
DISTRICT_NUMBERS = ["DIST", lookups.DIST_LGD]

CROP_COLUMNS = list(lookups.CROP_INFO_COLUMNS) + list(lookups.RATIO_COLUMNS)
CROP_EDITABLE = ["SEASON", "CROPCODE", "CROPNAME", "CROP_CD", "CROP_NM", "MAX_WEIGHT"] + list(lookups.RATIO_COLUMNS)
CROP_KEY = ["STATE", "SEASON", "CROPCODE", "CROPNAME", "CROP_CD", "CROP_NM"]
CROP_REQUIRED = ["CROPCODE"]
CROP_NUMBERS = ["SEASON", "CROPCODE", "CROP_CD", "MAX_WEIGHT"] + list(lookups.RATIO_COLUMNS)


@dataclass
class Table:
    """One reference file as edited: its rows (original column names) and upper-case name -> file name."""
    path: Path
    df: pd.DataFrame
    names: dict[str, str]

    def col(self, upper: str) -> str:
        """The file's name of a column, the column added (blank) when the file has none."""
        if upper not in self.names:
            self.df[upper] = ""
            self.names[upper] = upper
        return self.names[upper]

    def rows(self, columns: list[str]) -> pd.DataFrame:
        """All rows in `columns` (upper-case names, missing ones blank) + ROW, values cleaned."""
        out = pd.DataFrame({c: (self.df[self.names[c]].map(clean) if c in self.names else "")
                            for c in columns}, index=self.df.index)
        out[ROW] = [str(i) for i in range(len(self.df))]
        return out.reset_index(drop=True)


def _load(path: Path, default_columns: list[str]) -> Table:
    df = read_csv_str(path) if path.exists() else pd.DataFrame(columns=default_columns)
    df = df.reset_index(drop=True).fillna("")
    names: dict[str, str] = {}
    for c in df.columns:
        names.setdefault(c.strip().upper(), c)              # a repeated name: the first one
    return Table(path, df, names)


def state_choices() -> list[tuple[str, str]]:
    """(STATE 2-digit, name) of every state in state_info.csv, district_info.csv or crop_info.csv, in code order."""
    names = dict(zip(lookups.load_state_info()["STATE"], lookups.load_state_info()["STATENAME"]))
    codes = set(names)
    for t in (load_districts(), load_crops()):
        codes |= {pad(s, 2) for s in t.rows(["STATE"])["STATE"] if clean(s)}
    return [(c, names.get(c, "")) for c in sorted(codes, key=lambda c: (not c.isdigit(), c))]


# ---------------------------------------------------------------- 1.2 districts
def load_districts() -> Table:
    lookups.check_district_info(paths.district_info_file())     # earlier layout: ValueError (rebuild it first)
    return _load(paths.district_info_file(), DISTRICT_COLUMNS + [TIMESTAMP])


def district_rows(state: str) -> pd.DataFrame:
    """The state's rows of district_info.csv (DISTRICT_COLUMNS + TIMESTAMP + ROW), in DIST order."""
    rows = load_districts().rows(DISTRICT_COLUMNS + [TIMESTAMP])
    rows = rows[rows["STATE"].map(lambda v: pad(v, 2)) == pad(state, 2)]
    return rows.sort_values("DIST", key=lambda s: s.map(lambda v: pad(v, 2)), kind="stable").reset_index(drop=True)


def new_district(state: str) -> dict[str, str]:
    """A blank row for the state: STATE, and STATE_SHORT / STATE_NM / STATE_HNM of its other rows."""
    rows = district_rows(state)
    row = {c: "" for c in DISTRICT_COLUMNS}
    row["STATE"] = pad(state, 2)
    for c in ("STATE_SHORT", "STATE_NM", "STATE_HNM"):
        used = [v for v in rows[c] if v] if len(rows) else []
        row[c] = max(set(used), key=used.count) if used else ""
    if not row["STATE_NM"]:
        row["STATE_NM"] = lookups.state_name(state)
    return row


def district_blanks(values: dict) -> list[str]:
    """The columns left blank (the Save button stays disabled while there is one)."""
    return [c for c in DISTRICT_COLUMNS if not clean(values.get(c, ""))]


def save_district(values: dict, row: int | None = None, original: dict | None = None,
                  now: datetime | None = None) -> list[str]:
    """Save one row of district_info.csv: row = its ROW (None: a new row), original = the row as loaded (the file
    must still have it there). Returns the problems ([] = saved)."""
    v = {c: clean(values.get(c, "")) for c in DISTRICT_COLUMNS}
    errors = [f"{c} is blank" for c in district_blanks(v)]
    errors += [f"{c} '{v[c]}' is not a number" for c in DISTRICT_NUMBERS if v[c] and not v[c].isdigit()]
    if errors:
        return errors
    v["STATE"], v["DIST"] = pad(v["STATE"], 2), pad(v["DIST"], 2)
    t = load_districts()
    rows = t.rows(DISTRICT_COLUMNS)
    errors = _moved(rows, row, original, ["STATE", "DIST"])
    if errors:
        return errors
    others = rows if row is None else rows.drop(index=row)
    for _i, r in others.iterrows():
        where = f"row {int(r[ROW]) + 2} of {t.path.name}: STATE {r['STATE']} DIST {r['DIST']} {r['DIST_NM']}"
        if (pad(r["STATE"], 2), pad(r["DIST"], 2)) == (v["STATE"], v["DIST"]):
            errors.append(f"STATE {v['STATE']} + DIST {v['DIST']} is already used ({where})")
        if r[lookups.DIST_LGD] and r[lookups.DIST_LGD] == v[lookups.DIST_LGD]:
            errors.append(f"DIST_LGD {v[lookups.DIST_LGD]} is already used ({where})")
    if errors:
        return errors
    _write(t, row, v, now)
    return []


# ---------------------------------------------------------------- 1.3 crops
def load_crops() -> Table:
    return _load(paths.crop_info_file(), CROP_COLUMNS + [TIMESTAMP])


def season_choices(state: str) -> list[tuple[str, str]]:
    """(SEASON without leading zeros, name) of every season of the state in crop_info.csv or in its Master Lists (a
    new season can get its first crop), in code order. The name is the Master List's SEASONNAME (newest year first);
    "" when no Master List has the season."""
    codes = {strip_zeros(s) for s in crop_rows(state)["SEASON"] if strip_zeros(s)}
    names: dict[str, str] = {}
    info = lookups.load_state_info()
    state_name = dict(zip(info["STATE"].map(lambda v: pad(v, 2)), info["STATENAME"])).get(pad(state, 2), "")
    for year in sorted(repo.masterlist_years(), reverse=True) if state_name else []:
        ml = repo.load_masterlist(state_name, year)
        if ml.empty or "SEASONCODE" not in ml.columns:
            continue
        for code, name in zip(ml["SEASONCODE"].map(strip_zeros), ml.get("SEASONNAME", pd.Series("", ml.index))):
            if code:
                codes.add(code)
                names.setdefault(code, clean(name))
    order = sorted(codes, key=lambda c: (not c.isdigit(), c.zfill(3)))
    return [(c, names.get(c, "")) for c in order]


def crop_rows(state: str, season: str | None = None) -> pd.DataFrame:
    """The state's rows of crop_info.csv (CROP_COLUMNS + TIMESTAMP + ROW), by SEASON and CROPCODE; season (leading
    zeros ignored) keeps only that season's rows, None all."""
    rows = load_crops().rows(CROP_COLUMNS + [TIMESTAMP])
    rows = rows[rows["STATE"].map(lambda v: pad(v, 2)) == pad(state, 2)]
    if season is not None:
        rows = rows[rows["SEASON"].map(strip_zeros) == strip_zeros(season)]
    order = rows["SEASON"].map(lambda s: strip_zeros(s).zfill(3)) + rows["CROPCODE"].map(crop4)
    return rows.assign(_o=order).sort_values("_o", kind="stable").drop(columns="_o").reset_index(drop=True)


def new_crop(state: str, season: str = "") -> dict[str, str]:
    row = {c: "" for c in CROP_COLUMNS}
    row["STATE"] = pad(state, 2)
    row["SEASON"] = strip_zeros(season)
    return row


def crop_blanks(values: dict) -> list[str]:
    return [c for c in CROP_REQUIRED if not clean(values.get(c, ""))]


def _number(v: str) -> bool:
    try:
        float(v)
        return True
    except ValueError:
        return False


def _crop_key(r: dict) -> tuple:
    return (pad(r.get("STATE", ""), 2), strip_zeros(r.get("SEASON", "")), crop4(r.get("CROPCODE", "")),
            name_key(r.get("CROPNAME", "")), strip_zeros(r.get("CROP_CD", "")), name_key(r.get("CROP_NM", "")))


def save_crop(values: dict, row: int | None = None, original: dict | None = None,
              now: datetime | None = None) -> list[str]:
    """Save one row of crop_info.csv (as save_district). SEASON is written without leading zeros, CROPCODE with 4
    digits; MAX_WEIGHT and the ratios must be numbers when filled."""
    v = {c: clean(values.get(c, "")) for c in CROP_COLUMNS}
    errors = [f"{c} is blank" for c in crop_blanks(v)]
    errors += [f"{c} '{v[c]}' is not a number" for c in CROP_NUMBERS if v[c] and not _number(v[c])]
    if errors:
        return errors
    v["STATE"] = pad(v["STATE"], 2)
    v["SEASON"] = strip_zeros(v["SEASON"]) if v["SEASON"] else ""
    v["CROPCODE"] = crop4(v["CROPCODE"])
    t = load_crops()
    rows = t.rows(CROP_COLUMNS)
    errors = _moved(rows, row, original, ["STATE", "SEASON", "CROPCODE"])
    if errors:
        return errors
    key = _crop_key(v)
    others = rows if row is None else rows.drop(index=row)
    for _i, r in others.iterrows():
        if _crop_key(r) == key:
            errors.append(f"STATE + SEASON + CROPCODE + CROPNAME + CROP_CD + CROP_NM is already used (row "
                          f"{int(r[ROW]) + 2} of {t.path.name}: {r['STATE']}, {r['SEASON']}, {r['CROPCODE']}, "
                          f"{r['CROPNAME']}, {r['CROP_CD']}, {r['CROP_NM']})")
    if errors:
        return errors
    _write(t, row, v, now)
    return []


# ---------------------------------------------------------------- shared
def _moved(rows: pd.DataFrame, row: int | None, original: dict | None, key: list[str]) -> list[str]:
    """[] when the edited row is still where it was loaded (the file may have changed since: Module 1, Excel)."""
    if row is None:
        return []
    if not 0 <= row < len(rows) or (original is not None and
                                    any(clean(rows.at[row, c]) != clean(original.get(c, "")) for c in key)):
        return ["the file has changed since the rows were shown — press Submit again"]
    return []


def _write(t: Table, row: int | None, values: dict, now: datetime | None) -> None:
    stamp = f"{now or datetime.now():%Y-%m-%d %H:%M:%S}"
    cols = {c: t.col(c) for c in list(values) + [TIMESTAMP]}
    if row is None:
        row = len(t.df)
        t.df.loc[row] = ""
    for c, v in values.items():
        t.df.at[row, cols[c]] = v
    t.df.at[row, cols[TIMESTAMP]] = stamp
    write_csv_atomic(t.df.fillna(""), t.path)


# ---------------------------------------------------------------- delete rows (owner, 2026-12-04, F47)
def _delete(t: Table, columns: list[str], key: list[str], picked: list[dict]) -> list[str]:
    """Remove the picked rows (each a screen row with ROW and its key) from the file; nothing is removed when one of
    them is no longer where it was shown. Returns the problems ([] = deleted)."""
    rows = t.rows(columns)
    errors = []
    for r in picked:
        errors += _moved(rows, int(r[ROW]), r, key)
    if errors:
        return errors[:1]
    drop = {int(r[ROW]) for r in picked}
    t.df = t.df.drop(index=[i for i in drop if i in t.df.index]).reset_index(drop=True)
    write_csv_atomic(t.df.fillna(""), t.path)
    return []


def delete_districts(picked: list[dict]) -> list[str]:
    """Delete rows of district_info.csv (screen rows of district_rows)."""
    return _delete(load_districts(), DISTRICT_COLUMNS, ["STATE", "DIST", lookups.DIST_LGD], picked) if picked else []


def delete_crops(picked: list[dict]) -> list[str]:
    """Delete rows of crop_info.csv (screen rows of crop_rows)."""
    return _delete(load_crops(), CROP_COLUMNS, CROP_KEY, picked) if picked else []
