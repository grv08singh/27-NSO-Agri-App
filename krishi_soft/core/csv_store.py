"""CSV read/write: always strings, UTF-8 with BOM, atomic replace."""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

ENCODING = "utf-8-sig"


def read_csv_str(path: Path, columns: list[str] | None = None) -> pd.DataFrame:
    """CSV as all-string DataFrame; a missing file gives an empty frame with `columns`."""
    path = Path(path)
    if not path.exists():
        return pd.DataFrame(columns=columns or [])
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding=ENCODING)
    if columns:
        df = df.reindex(columns=list(dict.fromkeys(list(df.columns) + columns)), fill_value="")
    return df


def write_csv_atomic(df: pd.DataFrame, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    df.to_csv(tmp, index=False, encoding=ENCODING)
    os.replace(tmp, path)
    return path


def union_columns(*frames: pd.DataFrame) -> list[str]:
    cols: list[str] = []
    for f in frames:
        for c in f.columns:
            if c not in cols:
                cols.append(c)
    return cols


def replace_groups(existing: pd.DataFrame, new: pd.DataFrame, key: str = "UID") -> pd.DataFrame:
    """Rows of `existing` whose key appears in `new` are dropped, then `new` is appended."""
    cols = union_columns(existing, new)
    if existing.empty:
        return new.reindex(columns=cols, fill_value="").reset_index(drop=True)
    keep = existing[~existing[key].isin(set(new[key]))]
    out = pd.concat([keep.reindex(columns=cols, fill_value=""), new.reindex(columns=cols, fill_value="")],
                    ignore_index=True)
    return out.fillna("")
