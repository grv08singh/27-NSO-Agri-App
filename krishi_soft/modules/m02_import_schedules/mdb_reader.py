"""Read Schedule 2.0 tables from an Access .mdb/.accdb.

The file is copied to a temporary folder first: opening an .mdb with the Access ODBC driver can rewrite
it (README F16), and the user's file must never change.
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pandas as pd

from krishi_soft.core.codes import clean
from krishi_soft.core.repo import ALL_TABLES

DRIVER = "Microsoft Access Driver (*.mdb, *.accdb)"
EXTRA_TABLES = ["EXPTMASTER"]


def _cell(v) -> str:
    if isinstance(v, (bytes, bytearray)):
        return ""
    return clean(v)


def read_mdb(path: Path) -> dict[str, pd.DataFrame]:
    """{table name: all-string DataFrame} for Sch20RC7, every Sch20Block* table and EXPTMASTER present."""
    import pyodbc                                   # imported here so the rest of the app runs without it

    if DRIVER not in pyodbc.drivers():
        raise RuntimeError(f"ODBC driver '{DRIVER}' is not installed on this PC")
    wanted = {t.lower(): t for t in ALL_TABLES + EXTRA_TABLES}
    out: dict[str, pd.DataFrame] = {}
    with tempfile.TemporaryDirectory(prefix="krishi_mdb_") as tmp:
        copy = Path(tmp) / Path(path).name
        shutil.copy2(path, copy)
        con = pyodbc.connect(f"DRIVER={{{DRIVER}}};DBQ={copy};", autocommit=True)
        try:
            cur = con.cursor()
            present = [t.table_name for t in cur.tables(tableType="TABLE")]
            for name in present:
                canonical = wanted.get(name.lower())
                if not canonical:
                    continue
                cur.execute(f"SELECT * FROM [{name}]")   # cursor.columns() fails on this driver (UTF-16 error)
                cols = [d[0] for d in cur.description]
                rows = [[_cell(v) for v in r] for r in cur.fetchall()]
                out[canonical] = pd.DataFrame(rows, columns=cols, dtype=str)
        finally:
            con.close()
    return out
