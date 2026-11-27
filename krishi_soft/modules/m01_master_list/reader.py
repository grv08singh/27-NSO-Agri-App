"""Reading Master List workbooks: find the header row of each sheet and normalise column names."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from krishi_soft.core.codes import clean

ML_COLUMNS = ["YEAR", "SEASONCODE", "SEASONNAME", "HSEASONNAME", "SAMPLE", "SAMPLENAME", "SHORTSAMPLE",
              "HSAMPLENAME", "STATE", "STATENAME", "SHORTSTATE", "HSTATENAME", "ROCODE", "RONAME", "HRONAME",
              "SROCODE", "SRONAME", "HSRONAME", "DISTRICT", "DISTRICTNAME", "HDISTRICTNAME", "SELORDER", "EXPT",
              "CROPCODE", "CROPNAME", "HCROPNAME", "STATUS", "EXPTID", "PRTID"]
ALIASES = {"PRITID": "PRTID"}
REQUIRED_HEADER = {"YEAR", "SEASONCODE", "CROPCODE"}
HEADER_SCAN_ROWS = 10


@dataclass
class Sheet:
    file: Path
    name: str
    data: pd.DataFrame          # normalised columns, all strings
    first_row: int              # Excel row number of data[0]


def normalize_header(cells: list) -> list[str]:
    out: list[str] = []
    for i, c in enumerate(cells):
        h = clean(c).split("/")[0]              # bilingual headers: 'STATE /राज्य संकेतांक' -> 'STATE'
        h = "".join(h.upper().split())
        h = ALIASES.get(h, h)
        if h == "" and out and out[-1] == "SEASONNAME":
            h = "HSEASONNAME"                   # a blank header seen in place of HSEASONNAME
        out.append(h or f"_BLANK{i}")
    return out


def _header_row(raw: pd.DataFrame) -> int | None:
    for i in range(min(HEADER_SCAN_ROWS, len(raw))):
        if REQUIRED_HEADER <= set(normalize_header(list(raw.iloc[i]))):
            return i
    return None


def _to_sheet(file: Path, name: str, raw: pd.DataFrame) -> Sheet | None:
    h = _header_row(raw)
    if h is None:
        return None
    cols = normalize_header(list(raw.iloc[h]))
    data = raw.iloc[h + 1:].copy()
    data.columns = cols
    data = data.loc[:, ~pd.Index(cols).duplicated()]
    data = data[[c for c in data.columns if not c.startswith("_BLANK")]]
    data = data.map(clean)
    first_row = h + 2                       # header is Excel row h+1
    data.index = range(first_row, first_row + len(data))
    data = data[(data != "").any(axis=1)]
    return Sheet(file, name, data, first_row)


def read_sheets(file: Path) -> tuple[list[Sheet], list[str]]:
    """(sheets with a Master List header, names of sheets skipped for having none)."""
    if file.suffix.lower() == ".csv":
        raws = {file.stem: pd.read_csv(file, header=None, dtype=str, keep_default_na=False,
                                       encoding_errors="replace")}
    else:
        raws = pd.read_excel(file, sheet_name=None, header=None, dtype=str)
    sheets, skipped = [], []
    for name, raw in raws.items():
        s = _to_sheet(file, str(name), raw)
        (sheets.append(s) if s is not None else skipped.append(str(name)))
    return sheets, skipped
