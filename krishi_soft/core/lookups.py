"""Reference tables in a00_common_db: crop_info.csv (owner-maintained) and state_info.csv."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from krishi_soft.core import paths
from krishi_soft.core.codes import clean, crop4, crop_cd, pad, strip_zeros
from krishi_soft.core.csv_store import read_csv_str, write_csv_atomic

STATE_INFO_COLUMNS = ["STATE", "STATENAME", "SHORTSTATE", "HOME_ORDER"]
CropKey = tuple[str, str, str]          # (STATE 2-digit, SEASON zero-stripped, CROPCODE 4-digit)


def crop_key(state, season, cropcode) -> CropKey:
    return pad(state, 2), strip_zeros(season), crop4(cropcode)


@dataclass
class CropInfo:
    rows: dict[CropKey, dict] = field(default_factory=dict)   # unique keys only
    duplicates: pd.DataFrame = field(default_factory=pd.DataFrame)
    file_missing: bool = False

    def name(self, key: CropKey) -> str:
        return self.rows.get(key, {}).get("CROP_NM", "")

    def max_weight(self, key: CropKey) -> float | None:
        v = clean(self.rows.get(key, {}).get("MAX_WEIGHT", ""))
        try:
            return float(v) if v else None
        except ValueError:
            return None

    def has(self, key: CropKey) -> bool:
        return key in self.rows

    def value(self, key: CropKey, column: str) -> str:
        """Any crop_info column of one crop ('' when the crop or the column is missing)."""
        return clean(self.rows.get(key, {}).get(column.upper(), ""))

    def crop_cd_messages(self) -> list[str]:
        """crop_info rows whose CROP_CD is not the first 2 digits of CROPCODE (README F15)."""
        out = []
        for (state, season, code), r in sorted(self.rows.items()):
            given = clean(r.get("CROP_CD", ""))
            if given and given != crop_cd(code):
                out.append(f"crop_info.csv: STATE {state}, SEASON {season}, CROPCODE {code} ({r.get('CROPNAME', '')}) "
                           f"has CROP_CD '{given}', expected '{crop_cd(code)}' — the app uses '{crop_cd(code)}'")
        return out

    def duplicate_messages(self) -> list[str]:
        if self.duplicates.empty:
            return []
        out = []
        for key, g in self.duplicates.groupby(["STATE", "SEASON", "CROPCODE"]):
            names = ", ".join(g["CROPNAME"].astype(str))
            out.append(f"crop_info.csv: STATE {key[0]}, SEASON {key[1]}, CROPCODE {key[2]} appears "
                       f"{len(g)} times ({names}) — this crop is treated as unknown until fixed")
        return out


def load_crop_info() -> CropInfo:
    f = paths.crop_info_file()
    if not f.exists():
        return CropInfo(file_missing=True)
    df = read_csv_str(f)
    df.columns = [c.strip().upper() for c in df.columns]
    for c in ("STATE", "SEASON", "CROPCODE", "CROPNAME", "CROP_NM", "MAX_WEIGHT"):
        if c not in df.columns:
            df[c] = ""
    df["STATE"] = df["STATE"].map(lambda v: pad(v, 2))
    df["SEASON"] = df["SEASON"].map(strip_zeros)
    df["CROPCODE"] = df["CROPCODE"].map(crop4)
    dup_mask = df.duplicated(["STATE", "SEASON", "CROPCODE"], keep=False)
    rows = {crop_key(r["STATE"], r["SEASON"], r["CROPCODE"]): r for r in df[~dup_mask].to_dict("records")}
    return CropInfo(rows=rows, duplicates=df[dup_mask].copy())


DISTRICT_INFO_COLUMNS = ["STATE", "STATENAME", "DISTRICT", "DISTRICTNAME", "HDISTRICTNAME"]
CROP_INFO_COLUMNS = ["STATE", "SEASON", "CROPCODE", "CROPNAME", "CROP_CD", "CROP_NM", "MAX_WEIGHT"]
_IRRIGATION_TAGS = {"UI", "IR"}          # unirrigated / irrigated markers in Master List crop names


@dataclass
class InfoUpdate:
    """What an automatic update of a reference file did."""
    added: pd.DataFrame                                   # new key rows appended
    dropped: pd.DataFrame                                 # duplicate-key rows removed (later repeats)
    conflicts: dict = field(default_factory=dict)         # key -> different spellings seen (districts)


def _most_common(values: pd.Series) -> str:
    v = values.map(clean)
    v = v[v != ""]
    return v.mode().iat[0] if len(v) else ""


def _merge_info(path, default_cols: list[str], key_of, new_rows: list[dict]) -> InfoUpdate:
    """Shared by crop_info / district_info: one row per key, owner's rows kept as they are.

    - existing rows whose key repeats an earlier row are removed (first one kept) -> `dropped`
    - `new_rows` whose key is not in the file are appended (in key order) -> `added`
    - the file keeps its own column names / order; written once, only if something changed.
    key_of(record with UPPER-CASE column names) -> normalised key.
    """
    existing = read_csv_str(path) if path.exists() else pd.DataFrame(columns=default_cols)
    upper = {c: c.strip().upper() for c in existing.columns}
    keys = pd.Series([key_of(r) for r in existing.rename(columns=upper).to_dict("records")],
                     index=existing.index, dtype=object)
    dup = keys.duplicated(keep="first")
    dropped, existing = existing[dup], existing[~dup]
    known = set(keys[~dup])
    seen, add = set(), []
    for r in new_rows:
        k = key_of(r)
        if k not in known and k not in seen:
            seen.add(k)
            add.append(r)
    added = pd.DataFrame(add, columns=default_cols)
    if len(dropped) or len(added):
        cols = list(existing.columns) or default_cols
        by_upper = {v: k for k, v in upper.items()}
        out = pd.concat([existing, added.rename(columns={c: by_upper.get(c, c) for c in added.columns})],
                        ignore_index=True)
        write_csv_atomic(out[cols + [c for c in out.columns if c not in cols]].fillna(""), path)
    return InfoUpdate(added, dropped.rename(columns=upper).reset_index(drop=True))


def _district_key(r: dict) -> tuple[str, str]:
    return pad(r.get("STATE", ""), 2), pad(r.get("DISTRICT", ""), 2)


def add_missing_districts(found: pd.DataFrame, state_names: dict[str, str]) -> InfoUpdate:
    """Update district_info.csv from Master List rows: one row per STATE + DISTRICT.

    New districts are appended with the most common DISTRICTNAME / HDISTRICTNAME of the Master Lists and
    STATENAME from state_info.csv. Owner's rows are never changed; repeated keys are removed (first kept).
    `conflicts` lists districts spelt differently in the Master Lists (ignoring case and spaces).
    """
    d = found.reindex(columns=["STATE", "DISTRICT", "DISTRICTNAME", "HDISTRICTNAME"], fill_value="").copy()
    d["STATE"] = d["STATE"].map(lambda v: pad(v, 2))
    d["DISTRICT"] = d["DISTRICT"].map(lambda v: pad(v, 2))
    d = d[d["STATE"].str.isdigit() & d["DISTRICT"].str.isdigit()]
    new, conflicts = [], {}
    for key, g in d.groupby(["STATE", "DISTRICT"], sort=True):
        names = g["DISTRICTNAME"].map(clean)
        names = names[names != ""]
        # spellings that differ only in case / spaces count as one name; the most used name wins,
        # written in its most used spelling
        norm = names.map(lambda n: "".join(n.upper().split()))
        groups = norm.value_counts()                                  # most used first
        spelled = [names[norm == g_].value_counts().index[0] for g_ in groups.index]
        if len(spelled) > 1:
            conflicts[key] = spelled
        new.append({"STATE": key[0], "STATENAME": state_names.get(key[0], ""), "DISTRICT": key[1],
                    "DISTRICTNAME": spelled[0] if spelled else "", "HDISTRICTNAME": _most_common(g["HDISTRICTNAME"])})
    upd = _merge_info(paths.district_info_file(), DISTRICT_INFO_COLUMNS, _district_key, new)
    added_keys = set(zip(upd.added["STATE"], upd.added["DISTRICT"]))
    upd.conflicts = {k: v for k, v in conflicts.items() if k in added_keys}   # only when the name is chosen
    return upd


def default_crop_nm(cropname: str) -> str:
    """Tidy crop name without the irrigation tag, upper case, no stray spaces:
    JOWAR_UI -> JOWAR, COTTON_UI_A -> COTTON_A, 'PADDY_ HY_IR' -> PADDY_HY, Bajra -> BAJRA, 'R & M' -> R & M."""
    name = " ".join(clean(cropname).upper().split())
    parts = [p.strip() for p in name.split("_")]
    kept = [p for p in parts if p and p not in _IRRIGATION_TAGS]
    return "_".join(kept) or name


def _crop_key_of(r: dict) -> CropKey:
    return crop_key(r.get("STATE", ""), r.get("SEASON", ""), r.get("CROPCODE", ""))


def add_missing_crops(found: pd.DataFrame) -> InfoUpdate:
    """Update crop_info.csv from Master List rows (STATE, SEASONCODE, CROPCODE, CROPNAME): one row per
    STATE + SEASON + CROPCODE. New crops are appended (CROPNAME = most common name, CROP_CD = first 2 digits,
    CROP_NM = default_crop_nm, MAX_WEIGHT blank). Owner's rows and their CROP_NM / MAX_WEIGHT are never
    changed; repeated keys are removed (first kept). The file is created if missing.
    """
    f2 = found.assign(_KEY=[crop_key(s, se, c) for s, se, c in
                            zip(found["STATE"], found["SEASONCODE"], found["CROPCODE"])])
    f2 = f2[f2["_KEY"].map(lambda k: all(k) and k[2].isdigit())]
    new = []
    for key, g in f2.groupby("_KEY", sort=True):
        name = _most_common(g["CROPNAME"])
        new.append({"STATE": key[0], "SEASON": key[1], "CROPCODE": key[2], "CROPNAME": name,
                    "CROP_CD": crop_cd(key[2]), "CROP_NM": default_crop_nm(name), "MAX_WEIGHT": ""})
    return _merge_info(paths.crop_info_file(), CROP_INFO_COLUMNS, _crop_key_of, new)


RATIO_COLUMNS = ["DRIAGE_RATIO", "RECOVERY_RATIO", "CONVERSION_FACTOR"]    # used by Module 7.1


def set_crop_values(updates: dict[CropKey, dict[str, str]], base: dict[CropKey, dict] | None = None) -> int:
    """Write column values (e.g. RATIO_COLUMNS) into crop_info.csv for the given crops.

    The owner's other columns and rows stay as they are; a missing column is added at the end. A crop not in
    the file is appended using `base[key]` (CROPNAME, CROP_CD, CROP_NM). Returns the number of cells changed.
    """
    f = paths.crop_info_file()
    df = read_csv_str(f) if f.exists() else pd.DataFrame(columns=CROP_INFO_COLUMNS + RATIO_COLUMNS)
    upper = {c.strip().upper(): c for c in df.columns}
    for col in {c for vals in updates.values() for c in vals}:
        if col.upper() not in upper:
            df[col] = ""
            upper[col.upper()] = col
    keys = [crop_key(r.get(upper.get("STATE", ""), ""), r.get(upper.get("SEASON", ""), ""),
                     r.get(upper.get("CROPCODE", ""), "")) for r in df.to_dict("records")]
    changed = 0
    for key, vals in updates.items():
        rows = [i for i, k in enumerate(keys) if k == key]
        if not rows:
            b = (base or {}).get(key, {})
            new = {c: "" for c in df.columns}
            new.update({upper["STATE"]: key[0], upper["SEASON"]: key[1], upper["CROPCODE"]: key[2]})
            for col in ("CROPNAME", "CROP_CD", "CROP_NM"):
                if col in upper:
                    new[upper[col]] = clean(b.get(col, crop_cd(key[2]) if col == "CROP_CD" else ""))
            df = pd.concat([df, pd.DataFrame([new])], ignore_index=True)
            keys.append(key)
            rows = [len(df) - 1]
        for i in rows[:1]:                                   # a duplicated key: only its first row
            for col, v in vals.items():
                c = upper[col.upper()]
                if clean(df.at[i, c]) != clean(v):
                    df.at[i, c] = clean(v)
                    changed += 1
    if changed:
        write_csv_atomic(df.fillna(""), f)
    return changed


# ---------------------------------------------------------------- states
def load_state_info() -> pd.DataFrame:
    df = read_csv_str(paths.state_info_file(), STATE_INFO_COLUMNS)
    df["STATE"] = df["STATE"].map(lambda v: pad(v, 2))
    order = pd.to_numeric(df["HOME_ORDER"], errors="coerce")
    return df.assign(_o=order).sort_values(["_o", "STATENAME"]).drop(columns="_o").reset_index(drop=True)


def nice_state_name(name: str) -> str:
    n = " ".join(clean(name).split())
    return n.title() if n.isupper() else n


def state_name(code: str, info: pd.DataFrame | None = None) -> str:
    info = load_state_info() if info is None else info
    hit = info[info["STATE"] == pad(code, 2)]
    return hit["STATENAME"].iloc[0] if len(hit) else ""


def ensure_states(found: dict[str, tuple[str, str]]) -> pd.DataFrame:
    """Register unknown state codes. found = {code: (name, short)}. Returns the updated table."""
    info = load_state_info()
    known = set(info["STATE"])
    new = []
    order = pd.to_numeric(info["HOME_ORDER"], errors="coerce").max()
    nxt = 0 if pd.isna(order) else int(order)
    for code, (name, short) in sorted(found.items()):
        code = pad(code, 2)
        if not code or code in known:
            continue
        nxt += 1
        new.append({"STATE": code, "STATENAME": nice_state_name(name) or f"State {code}",
                    "SHORTSTATE": clean(short), "HOME_ORDER": str(nxt)})
        known.add(code)
    if new:
        info = pd.concat([info, pd.DataFrame(new)], ignore_index=True)
        write_csv_atomic(info[STATE_INFO_COLUMNS], paths.state_info_file())
    return info
