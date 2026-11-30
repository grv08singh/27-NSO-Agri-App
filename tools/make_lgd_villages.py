"""Build artifacts/a00_common_db/lgd_villages.csv.gz (the village LGD look-up of Module 2) from the owner's mapping
test-data/08_LGD_Vill_From_Rajnish/DGCES–NSO All State Mapping.xlsx (sheet Sheet1, read only).

Kept: NSO state code, NSO district code (the codes of the Master List), sub-district and village name, village
LGD code — rows without an NSO state or district code are left out. Compressed (gzip) because the list has about
670,000 villages. Module 2 fills a Master List row's VILL_LGD when its village name (VILL_NM) is found exactly once
in its state + district (names compared in capitals, without dots, double spaces).

Usage:  python tools/make_lgd_villages.py [path to the mapping .xlsx]
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from krishi_soft.core import paths  # noqa: E402
from krishi_soft.core.codes import pad  # noqa: E402

SOURCE = ROOT / "test-data" / "08_LGD_Vill_From_Rajnish" / "DGCES–NSO All State Mapping.xlsx"
COLUMNS = {"NSO State Code": "STATE", "NSO District Code": "DISTRICT", "DGCES Sub-District Name": "SUBDISTRICT",
           "DGCES Village Name": "VILL_NM", "DGCES Village LGD Code": "VILL_LGD"}


def build(source: Path = SOURCE, target: Path | None = None) -> Path:
    target = target or paths.lgd_villages_file()
    df = pd.read_excel(source, sheet_name="Sheet1", dtype=str).fillna("")
    df = df[list(COLUMNS)].rename(columns=COLUMNS)
    for c in df.columns:
        df[c] = df[c].str.strip()
    df = df[(df["STATE"] != "") & (df["DISTRICT"] != "") & (df["VILL_NM"] != "") & (df["VILL_LGD"] != "")]
    df["STATE"] = df["STATE"].map(lambda v: pad(v, 2))
    df["DISTRICT"] = df["DISTRICT"].map(lambda v: pad(v, 2))
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    df.to_csv(tmp, index=False, encoding="utf-8-sig", compression="gzip")
    tmp.replace(target)
    return target


if __name__ == "__main__":
    out = build(Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE)
    print("written", out)
