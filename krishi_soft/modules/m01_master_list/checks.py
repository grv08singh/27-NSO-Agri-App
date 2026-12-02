"""Master List checks of test-data/10_ML_checks/masterlist_checks.py (the KrishiSoft rules), on the rows Module 1
read from one file (all its sheets). Problems are reported (Import_ML_errors.csv, the run report); rows are not
rejected for them — only rows without a usable Exp-ID are left out, as before (README §6 Module 1, §8 F24), and
rows whose state / RO / SRO / district columns differ from district_info.csv (service.district_mismatches, F43).

check_file(df, present) -> list of issues {SHEET, ROW, COLUMN, VALUE, PROBLEM}
  df:      the file's rows, Module 1 columns + _SHEET, _ROW (Excel row)
  present: the column names the file has (a missing column is reported once, not on every row)
"""
from __future__ import annotations

import re

import pandas as pd

KEY = "EXPTID"
# (name, exact digits for codes (0 = text), required)
COLUMNS: list[tuple[str, int, bool]] = [
    ("YEAR", 0, True), ("SEASONCODE", 1, True), ("SEASONNAME", 0, True), ("HSEASONNAME", 0, True),
    ("SAMPLE", 1, True), ("SAMPLENAME", 0, True), ("HSAMPLENAME", 0, True),
    ("STATE", 2, True), ("STATENAME", 0, True), ("SHORTSTATE", 0, True), ("HSTATENAME", 0, True),
    ("ROCODE", 3, True), ("RONAME", 0, True), ("HRONAME", 0, True),
    ("SROCODE", 4, True), ("SRONAME", 0, True), ("HSRONAME", 0, True),
    ("DISTRICT", 2, True), ("DISTRICTNAME", 0, True), ("HDISTRICTNAME", 0, True),
    ("SELORDER", 2, True), ("EXPT", 1, True),
    ("CROPCODE", 4, True), ("CROPNAME", 0, True), ("HCROPNAME", 0, True),
    ("STATUS", 0, False),
]
COLUMN_NAMES = [c[0] for c in COLUMNS]
ID_PARTS = ["SAMPLE", "STATE", "DISTRICT", "SELORDER", "CROPCODE", "EXPT"]
SAMPLE_NAMES = {"1": "CENTRAL", "2": "STATE"}
CODE_NAME_PAIRS = [
    ("SEASONCODE", "SEASONNAME"), ("SEASONCODE", "HSEASONNAME"),
    ("SAMPLE", "SAMPLENAME"), ("SAMPLE", "HSAMPLENAME"),
    ("STATE", "STATENAME"), ("STATE", "HSTATENAME"), ("STATE", "SHORTSTATE"),
    ("ROCODE", "RONAME"), ("ROCODE", "HRONAME"),
    ("SROCODE", "SRONAME"), ("SROCODE", "HSRONAME"),
    ("DISTRICT", "DISTRICTNAME"), ("DISTRICT", "HDISTRICTNAME"),
    ("CROPCODE", "CROPNAME"), ("CROPCODE", "HCROPNAME"),
]
YEAR_RE = re.compile(r"^(\d{4})-(\d{2})$")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
HINDI_COLUMNS = ["HSEASONNAME", "HSAMPLENAME", "HSTATENAME", "HRONAME", "HSRONAME", "HDISTRICTNAME", "HCROPNAME"]
ENGLISH_COLUMNS = ["SEASONNAME", "SAMPLENAME", "STATENAME", "SHORTSTATE", "RONAME", "SRONAME", "DISTRICTNAME",
                   "CROPNAME"]
SEASON_CODES = {"1", "2", "3", "4", "5", "6"}
EXPT_CODES = {"1", "2"}
MAX_SELORDER = 25            # as the AS 2.0 RC-7 validation ("Order of Selection")
RULES = [
    ("All columns", "The 26 columns YEAR … STATUS (any letter case or order); an EXPTID column must equal "
                    "SAMPLE+STATE+DISTRICT+SELORDER+CROPCODE+EXPT"),
    ("All cells", "Not blank (except STATUS)"),
    ("YEAR", "Like 2025-26 (second year follows the first); the same year in every row"),
    ("SEASONCODE", "1 digit, 1 to 6; a crop is in one season only"),
    ("SAMPLE", "1 (Central) or 2 (State); SAMPLENAME CENTRAL for 1, STATE for 2 (letter case ignored)"),
    ("STATE", "2 digits; one state per file"),
    ("ROCODE / SROCODE", "3 / 4 digits; RO code starts with the STATE code, SRO code with its RO code; a district "
                         "is under one SRO"),
    ("DISTRICT, SELORDER, EXPT, CROPCODE", "2, 2 (01 to 25), 1 (1 or 2), 4 digits; every village has experiments "
                                           "1 and 2"),
    ("Code and name", "Each code has one name (English, Hindi, short state name) and a name is not used for two codes"),
    ("Hindi / English", "H… columns in Hindi (Devanagari); the others without Hindi letters; SHORTSTATE 2 capitals"),
    ("Exp-ID", "SAMPLE+STATE+DISTRICT+SELORDER+CROPCODE+EXPT is unique (rows repeated exactly are kept once)"),
    ("STATUS", "Blank"),
]


def check_file(df: pd.DataFrame, present: set[str]) -> list[dict]:
    issues: list[dict] = []
    missing = [c for c, _w, req in COLUMNS if req and c not in present]
    if missing:
        issues.append({"SHEET": "", "ROW": "", "COLUMN": ", ".join(missing), "VALUE": "",
                       "PROBLEM": f"Column(s) missing in the file ({len(missing)})"})
    if df.empty:
        return issues
    df = df.reindex(columns=list(dict.fromkeys(COLUMN_NAMES + [KEY, "_SHEET", "_ROW"])), fill_value="").copy()
    df = df.fillna("").astype(str)
    df = df.drop_duplicates(subset=COLUMN_NAMES, keep="first").reset_index(drop=True)   # exact repeats: once
    has = lambda c: c in present
    rows, sheets = df["_ROW"], df["_SHEET"]

    def flag(mask: pd.Series, col: str, problem: str) -> None:
        if not has(col):
            return
        for r, sh, v in zip(rows[mask], sheets[mask], df.loc[mask, col]):
            issues.append({"SHEET": sh, "ROW": r, "COLUMN": col, "VALUE": v, "PROBLEM": problem})

    if has(KEY):                                                   # an EXPTID column agrees with its parts
        built = df[ID_PARTS].agg("".join, axis=1)
        bad = (df[KEY] != "") & (df[KEY] != built)
        for i in df.index[bad]:
            issues.append({"SHEET": sheets[i], "ROW": rows[i], "COLUMN": KEY, "VALUE": df.at[i, KEY],
                           "PROBLEM": f"EXPTID does not match its parts ({built[i]})"})

    for name, width, required in COLUMNS:                          # required cells and code widths
        s = df[name]
        blank = s == ""
        if required:
            flag(blank, name, "Blank")
        if width:
            flag(~blank & ~s.str.fullmatch(rf"\d{{{width}}}"), name, f"Must be exactly {width} digit(s)")

    years = df.loc[df["YEAR"] != "", "YEAR"]                       # one year, YYYY-YY
    fmt_bad = ~years.str.fullmatch(YEAR_RE.pattern)
    flag(fmt_bad.reindex(df.index, fill_value=False), "YEAR", "Must look like 2025-26")
    good = years[~fmt_bad]
    for y in good.unique():
        m = YEAR_RE.match(y)
        if (int(m.group(1)) + 1) % 100 != int(m.group(2)):
            flag(df["YEAR"] == y, "YEAR", "Second year must follow the first (e.g. 2025-26)")
    if good.nunique() > 1:
        main = good.mode().iloc[0]
        flag((df["YEAR"] != "") & (df["YEAR"] != main) & ~fmt_bad.reindex(df.index, fill_value=False), "YEAR",
             f"Different year from the rest of the file ({main}); one master list per year")

    states = df.loc[df["STATE"] != "", "STATE"]                    # one state per file
    if states.nunique() > 1:
        main = states.mode().iloc[0]
        flag((df["STATE"] != "") & (df["STATE"] != main), "STATE",
             f"Different state from the rest of the file ({main}); one master list per state")

    flag(df["SAMPLE"].ne("") & ~df["SAMPLE"].isin(SAMPLE_NAMES), "SAMPLE", "Must be 1 (Central) or 2 (State)")
    expected = df["SAMPLE"].map(SAMPLE_NAMES)
    flag(expected.notna() & (df["SAMPLENAME"].str.upper() != expected), "SAMPLENAME", "Does not match SAMPLE code")

    for code, name in CODE_NAME_PAIRS:                             # each code has one name (case ignored)
        if not (has(code) and has(name)):
            continue
        sub = df[(df[code] != "") & (df[name] != "")]
        upper = sub[name].str.upper()
        n = upper.groupby(sub[code]).nunique()
        for c in n[n > 1].index:
            counts = upper[sub[code] == c].value_counts()
            usual = counts.index[0]
            odd = (df[code] == c) & (df[name] != "") & (df[name].str.upper() != usual)
            flag(odd, name, f"{code} {c} is '{usual}' in {counts.iloc[0]} other row(s)")

    both = (df["SROCODE"].str.len() == 4) & (df["ROCODE"].str.len() == 3)
    flag(both & (df["SROCODE"].str[:3] != df["ROCODE"]), "SROCODE", "SRO code does not start with its RO code")

    exptid = df[ID_PARTS].agg("".join, axis=1)                     # Exp-ID unique
    complete = df[ID_PARTS].ne("").all(axis=1)
    dup = complete & exptid.duplicated(keep=False)
    for r, sh, e in zip(rows[dup], sheets[dup], exptid[dup]):
        issues.append({"SHEET": sh, "ROW": r, "COLUMN": KEY, "VALUE": e,
                       "PROBLEM": "Same Exp-ID with different data in another row"})

    def one_value_per_group(group: pd.Series, value: pd.Series, col: str, message: str) -> None:
        ok = (group != "") & (value != "")
        counts = value[ok].groupby(group[ok]).value_counts()
        for g in counts.index.get_level_values(0).unique():
            per = counts[g]
            if len(per) > 1:
                usual = per.index[0]
                flag(ok & (group == g) & (value != usual), col, message.format(g=g, usual=usual, n=per.iloc[0]))

    flag(df["SEASONCODE"].str.fullmatch(r"\d") & ~df["SEASONCODE"].isin(SEASON_CODES), "SEASONCODE", "Must be 1 to 6")
    flag(df["EXPT"].str.fullmatch(r"\d") & ~df["EXPT"].isin(EXPT_CODES), "EXPT", "Must be 1 or 2")
    sel = pd.to_numeric(df["SELORDER"].where(df["SELORDER"].str.fullmatch(r"\d{2}")), errors="coerce")
    flag(sel.notna() & ((sel < 1) | (sel > MAX_SELORDER)), "SELORDER", f"Must be 01 to {MAX_SELORDER:02d}")
    flag(df["SHORTSTATE"].ne("") & ~df["SHORTSTATE"].str.fullmatch(r"[A-Z]{2}"), "SHORTSTATE",
         "Must be 2 capital letters (e.g. BR)")
    flag(df["STATUS"] != "", "STATUS", "Must be blank")
    both = (df["ROCODE"].str.len() == 3) & (df["STATE"].str.len() == 2)
    flag(both & (df["ROCODE"].str[:2] != df["STATE"]), "ROCODE", "RO code does not start with the STATE code")
    one_value_per_group(df["DISTRICT"], df["SROCODE"], "SROCODE", "District {g} is under SRO {usual} in {n} other row(s)")
    one_value_per_group(df["CROPCODE"], df["SEASONCODE"], "SEASONCODE", "Crop {g} is in season {usual} in {n} other row(s)")
    for code, name in CODE_NAME_PAIRS:                             # a name is not used for two codes
        if code in ("STATE", "SAMPLE") or not (has(code) and has(name)):
            continue
        key = df[name].str.upper()
        if code == "CROPCODE":
            key = df["SEASONCODE"] + "|" + key
        one_value_per_group(key, df[code], name, f"Name '{{g}}' is also used for {code} {{usual}} ({{n}} row(s))")
    for i in issues:
        if i["PROBLEM"].startswith("Name '") and "|" in i["PROBLEM"]:
            i["PROBLEM"] = re.sub(r"Name '\d\|", "Name '", i["PROBLEM"])

    village = df["SAMPLE"] + "|" + df["DISTRICT"] + "|" + df["SELORDER"] + "|" + df["CROPCODE"]
    valid = df[ID_PARTS].ne("").all(axis=1) & df["EXPT"].isin(EXPT_CODES)
    have = df.loc[valid, "EXPT"].groupby(village[valid]).agg(lambda s: set(s))
    for v, expts in have.items():
        miss = EXPT_CODES - expts
        if miss:
            flag(valid & (village == v), "EXPT", f"Experiment {', '.join(sorted(miss))} missing for this village and crop")
    for col in HINDI_COLUMNS:
        flag(df[col].ne("") & ~df[col].str.contains(DEVANAGARI), col, "Must be written in Hindi")
    for col in ENGLISH_COLUMNS:
        flag(df[col].str.contains(DEVANAGARI), col, "Must be in English (has Hindi letters)")
    return issues
