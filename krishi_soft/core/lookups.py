"""Reference tables in a00_common_db: crop_info.csv (owner-maintained), district_info.csv and state_info.csv."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from krishi_soft.core import paths
from krishi_soft.core.codes import clean, crop4, crop_cd, name_key, pad, strip_zeros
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


# district_info.csv column <- Master List column (owner, 2026-12-02; README §4.4, §8 F42)
DISTRICT_INFO_FROM_ML = {
    "STATE": "STATE", "STATE_SHORT": "SHORTSTATE", "STATE_NM": "STATENAME", "STATE_HNM": "HSTATENAME",
    "RO": "ROCODE", "RO_NM": "RONAME", "RO_HNM": "HRONAME",
    "SRO": "SROCODE", "SRO_NM": "SRONAME", "SRO_HNM": "HSRONAME",
    "DIST": "DISTRICT", "DIST_NM": "DISTRICTNAME", "DIST_HNM": "HDISTRICTNAME"}
DIST_LGD = "DIST_LGD"                  # district LGD code (tools/add_district_lgd.py, F41)
DISTRICT_INFO_COLUMNS = list(DISTRICT_INFO_FROM_ML) + [DIST_LGD]
DISTRICT_KEY = ["STATE", "DIST"]
INFO_TIMESTAMP = "TIMESTAMP"            # district_info / crop_info: when the row was saved in Module 1.2 / 1.3
# the rows a value is chosen over: state columns over the whole state, RO / SRO names over every row of that RO /
# SRO code, the codes and district names over the district's rows (so one state, RO, SRO is spelt one way)
_DISTRICT_LEVELS = [(["STATE"], ["STATE_SHORT", "STATE_NM", "STATE_HNM"]),
                    (["STATE", "RO"], ["RO_NM", "RO_HNM"]),
                    (["STATE", "SRO"], ["SRO_NM", "SRO_HNM"]),
                    (DISTRICT_KEY, ["RO", "SRO", "DIST_NM", "DIST_HNM"])]
CROP_INFO_COLUMNS = ["STATE", "SEASON", "CROPCODE", "CROPNAME", "CROP_CD", "CROP_NM", "MAX_WEIGHT"]
_IRRIGATION_TAGS = {"UI", "IR"}          # unirrigated / irrigated markers in Master List crop names


@dataclass
class InfoUpdate:
    """What an automatic update of a reference file did."""
    added: pd.DataFrame                                   # new key rows appended
    dropped: pd.DataFrame                                 # duplicate-key rows removed (later repeats)
    conflicts: list = field(default_factory=list)         # values spelt differently (districts: district_rows)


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


def _spellings(values) -> list[str]:
    """Non-blank values, most used first; spellings with the same codes.name_key (case, spaces, invisible
    characters, Unicode form) count as one value, written in its most used spelling."""
    v = pd.Series(list(values), dtype=object).map(lambda s: " ".join(clean(s).split()))   # 'A\nB' -> 'A B'
    v = v[v != ""]
    norm = v.map(name_key)
    return [v[norm == g].value_counts().index[0] for g in norm.value_counts().index]


def district_rows(found: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """district_info.csv rows (DISTRICT_INFO_COLUMNS, DIST_LGD blank) from Master List rows: one per STATE + DIST
    (2-digit), in key order, each column from its Master List column (DISTRICT_INFO_FROM_ML) — the most used value
    (_spellings) over the rows of its level (_DISTRICT_LEVELS). Also the values seen with more than one spelling:
    dicts STATE, DIST (blank above district level), LEVEL ('STATE 33', 'RO 332', 'SRO 3322', 'DIST 05'), COLUMN,
    USED, ALSO."""
    d = pd.DataFrame({c: (found[m].map(clean) if m in found.columns else "")
                      for c, m in DISTRICT_INFO_FROM_ML.items()}, index=found.index)
    d["STATE"] = d["STATE"].map(lambda v: pad(v, 2))
    d["DIST"] = d["DIST"].map(lambda v: pad(v, 2))
    d = d[d["STATE"].str.isdigit() & d["DIST"].str.isdigit()]
    chosen: dict[tuple, dict] = {}
    conflicts = []
    for key, cols in _DISTRICT_LEVELS:
        for k, g in d.groupby(key, sort=True):
            k = k if isinstance(k, tuple) else (k,)
            vals = {}
            for c in cols:
                s = _spellings(g[c])
                vals[c] = s[0] if s else ""
                if len(s) > 1:
                    conflicts.append({"STATE": k[0], "DIST": k[1] if key == DISTRICT_KEY else "",
                                      "LEVEL": f"{key[-1]} {k[-1]}", "COLUMN": c, "USED": s[0],
                                      "ALSO": " / ".join(s[1:])})
            chosen[(tuple(key), k)] = vals
    rows = []
    for (key, k), v in chosen.items():
        if list(key) != DISTRICT_KEY:
            continue
        r = {"STATE": k[0], "DIST": k[1], **chosen[(("STATE",), k[:1])], **v, DIST_LGD: ""}
        r.update(chosen.get((("STATE", "RO"), (k[0], v["RO"])), {}))
        r.update(chosen.get((("STATE", "SRO"), (k[0], v["SRO"])), {}))
        rows.append(r)
    return pd.DataFrame(rows, columns=DISTRICT_INFO_COLUMNS).fillna(""), conflicts


def _district_key(r: dict) -> tuple[str, str]:
    return pad(r.get("STATE", ""), 2), pad(r.get("DIST", ""), 2)


def check_district_info(path) -> None:
    """An existing district_info.csv must have the key columns STATE and DIST: a file of the earlier layout
    (STATENAME, DISTRICT, ...) is rebuilt with tools/make_district_info.py, never guessed at."""
    if path.exists():
        have = {c.strip().upper() for c in read_csv_str(path).columns}
        missing = [c for c in DISTRICT_KEY if c not in have]
        if missing:
            raise ValueError(f"{path.name} has no {' / '.join(missing)} column (earlier layout?) — left unchanged; "
                             "rebuild it with: python tools/make_district_info.py")


def add_missing_districts(found: pd.DataFrame) -> InfoUpdate:
    """Update district_info.csv from Master List rows: one row per STATE + DIST.

    New districts are appended with every column taken from the Master Lists (district_rows) and a blank DIST_LGD.
    Owner's rows are never changed; repeated keys are removed (first kept). `conflicts` lists the values spelt
    differently in the Master Lists (ignoring case and spaces) for the added districts and their states.
    Raises ValueError when the file is of the earlier layout (check_district_info).
    """
    path = paths.district_info_file()
    check_district_info(path)
    rows, conflicts = district_rows(found)
    upd = _merge_info(path, DISTRICT_INFO_COLUMNS, _district_key, rows.to_dict("records"))
    added = set(zip(upd.added["STATE"], upd.added["DIST"]))
    states = {s for s, _ in added}
    upd.conflicts = [c for c in conflicts                     # only where a value is chosen now
                     if (c["STATE"], c["DIST"]) in added or (not c["DIST"] and c["STATE"] in states)]
    return upd


def load_district_info() -> pd.DataFrame | None:
    """district_info.csv in DISTRICT_INFO_COLUMNS (values cleaned, STATE / DIST 2-digit, first row of a repeated
    key); None when the file is missing or of the earlier layout (check_district_info)."""
    path = paths.district_info_file()
    try:
        check_district_info(path)
    except ValueError:
        return None
    if not path.exists():
        return None
    df = read_csv_str(path)
    df = df.rename(columns={c: c.strip().upper() for c in df.columns})
    df = df.loc[:, ~df.columns.duplicated()].reindex(columns=DISTRICT_INFO_COLUMNS, fill_value="").map(clean)
    df["STATE"] = df["STATE"].map(lambda v: pad(v, 2))
    df["DIST"] = df["DIST"].map(lambda v: pad(v, 2))
    return df.drop_duplicates(DISTRICT_KEY).reset_index(drop=True)


def district_lgd() -> dict[tuple[str, str], str]:
    """(STATE, DIST) 2-digit -> DIST_LGD of district_info.csv (blank codes left out). Module 1 fills the Master
    List's DIST_LGD from it."""
    df = load_district_info()
    if df is None:
        return {}
    return {(s, d): c for s, d, c in zip(df["STATE"], df["DIST"], df[DIST_LGD]) if c}


def set_district_lgd(codes: dict[tuple[str, str], str]) -> dict[str, list]:
    """Write DIST_LGD into district_info.csv for every row whose (STATE, DIST) is in codes (other rows keep
    theirs; the column is added after the file's own columns when missing). A row saved in Module 1.2 (a TIMESTAMP)
    keeps its code. Returns {'filled': keys, 'edited': keys kept for their TIMESTAMP, 'not_found': keys of the file
    without a code, 'not_in_file': keys of codes the file does not have}."""
    path = paths.district_info_file()
    check_district_info(path)
    df = read_csv_str(path) if path.exists() else pd.DataFrame(columns=DISTRICT_INFO_COLUMNS)
    upper = {c: c.strip().upper() for c in df.columns}
    col = next((c for c, u in upper.items() if u == DIST_LGD), DIST_LGD)
    if col not in df.columns:
        df[col] = ""
    records = df.rename(columns=upper).to_dict("records")
    keys = [_district_key(r) for r in records]
    filled, edited, not_found = [], [], []
    for i, k, r in zip(df.index, keys, records):
        if k in codes and clean(r.get(INFO_TIMESTAMP, "")):
            edited.append(k)
        elif k in codes:
            df.at[i, col] = clean(codes[k])
            filled.append(k)
        elif not clean(df.at[i, col]):
            not_found.append(k)
    write_csv_atomic(df.fillna(""), path)
    return {"filled": filled, "edited": edited, "not_found": not_found,
            "not_in_file": sorted(set(codes) - set(keys))}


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
