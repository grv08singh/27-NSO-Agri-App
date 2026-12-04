"""Which crops a step has already done, and from which inputs (owner, 2026-12-04, README §8 F47).

A step (Module 6.1 validation, 6.2 estimate, 6.3 IA sheet, 6.4 T-test, 6.5 Confidential Sheet) records, per
SEASON + SAMPLES + CROP, a SIGNATURE: a fingerprint (MD5) of the input rows the crop was done from. The crop counts as
done — its tick box is locked on the page — only while
  * the inputs give the same signature again (any changed value, added or removed row makes it differ), and
  * the step's output is still there: OUTPUT (a file name in the log's folder; blank = none) and, for a workbook,
    every sheet of SHEETS ('|'-separated).
Columns that only say when something was written (TIMESTAMP, UPDATED_ON, …) are left out of the signature, so
writing the same values again does not count as a change.

done_log.csv: STEP, SEASON, SAMPLES, CROP, SIGNATURE, OUTPUT, SHEETS, DONE_ON — one row per STEP + SEASON + SAMPLES +
CROP (the latest).
"""
from __future__ import annotations

import hashlib
import re
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd

from krishi_soft.core import repo
from krishi_soft.core.codes import clean

COLUMNS = ["STEP", "SEASON", "SAMPLES", "CROP", "SIGNATURE", "OUTPUT", "SHEETS", "DONE_ON"]
KEY = ["STEP", "SEASON", "SAMPLES", "CROP"]
VOLATILE = {"TIMESTAMP", "UPDATED_ON", "IGNORED_ON", "DONE_ON", "PREPARED_ON"}


def signature(*frames: pd.DataFrame) -> str:
    """MD5 of the frames' values: volatile columns dropped, columns and rows in a fixed order, values stripped."""
    h = hashlib.md5()
    for df in frames:
        if df is None:
            h.update(b"<none>")
            continue
        cols = sorted(c for c in df.columns if str(c).upper() not in VOLATILE)
        d = df[cols].astype(str).apply(lambda s: s.str.strip()) if cols else pd.DataFrame(index=df.index)
        rows = sorted("\x1f".join(r) for r in d.itertuples(index=False, name=None))
        h.update(("\x1e".join(cols) + "\x1d" + "\x1e".join(rows) + "\x1c").encode("utf-8"))
    return h.hexdigest()


def _load(path: Path) -> pd.DataFrame:
    return repo.load_cached(path).reindex(columns=COLUMNS, fill_value="")


def _norm(v) -> str:
    return clean(v)


def record(path: Path, step: str, season: str, samples: str, crops: dict[str, str], output: Path | None = None,
           sheets: list[str] | None = None) -> None:
    """crops: CROP -> signature of its inputs now. output: the file written (in the log's folder)."""
    if not crops:
        return
    df = _load(path)
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    new = pd.DataFrame([{"STEP": step, "SEASON": _norm(season), "SAMPLES": _norm(samples), "CROP": _norm(c),
                         "SIGNATURE": sig, "OUTPUT": Path(output).name if output else "",
                         "SHEETS": "|".join(sheets or []), "DONE_ON": now} for c, sig in crops.items()],
                       columns=COLUMNS)
    keys = set(map(tuple, new[KEY].values.tolist()))
    df = df[[tuple(r) not in keys for r in df[KEY].values.tolist()]] if not df.empty else df
    repo.save(pd.concat([df, new], ignore_index=True) if not df.empty else new, path)


def forget(path: Path, step: str, season: str, samples: str, crops) -> None:
    """The crops are no longer done (e.g. validation failed for them)."""
    df = _load(path)
    if df.empty:
        return
    crops = {_norm(c) for c in crops}
    hit = (df["STEP"] == step) & (df["SEASON"] == _norm(season)) & (df["SAMPLES"] == _norm(samples)) \
        & df["CROP"].isin(crops)
    if hit.any():
        repo.save(df[~hit], path)


def recorded(path: Path, step: str, season: str, samples: str) -> dict[str, dict]:
    """CROP -> its log row, for one step + season + samples."""
    df = _load(path)
    if df.empty:
        return {}
    d = df[(df["STEP"] == step) & (df["SEASON"] == _norm(season)) & (df["SAMPLES"] == _norm(samples))]
    return {r["CROP"]: r for r in d.to_dict("records")}


def sheet_names(book: Path) -> set[str]:
    """Sheet names of an .xlsx read from its workbook.xml (fast; no openpyxl); empty when unreadable."""
    try:
        with zipfile.ZipFile(book) as z:
            xml = z.read("xl/workbook.xml").decode("utf-8", "replace")
    except (OSError, KeyError, zipfile.BadZipFile):
        return set()
    names = re.findall(r'<(?:\w+:)?sheet\b[^>]*\bname="([^"]*)"', xml)
    return {n.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&apos;", "'") for n in names}


def output_present(folder: Path, row: dict) -> bool:
    out = clean(row.get("OUTPUT", ""))
    if not out:
        return True
    f = Path(folder) / out
    if not f.exists():
        return False
    sheets = [s for s in clean(row.get("SHEETS", "")).split("|") if s]
    return not sheets or set(sheets) <= sheet_names(f)


def done(path: Path, step: str, season: str, samples: str, current: dict[str, str]) -> set[str]:
    """The crops of `current` (CROP -> signature of its inputs now) that are done: same signature as recorded and
    the output still present."""
    rows = recorded(path, step, season, samples)
    out = set()
    for crop, sig in current.items():
        r = rows.get(_norm(crop))
        if r and r["SIGNATURE"] == sig and output_present(Path(path).parent, r):
            out.add(crop)
    return out
