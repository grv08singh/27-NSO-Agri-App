"""Fill DIST_LGD (district LGD code) in artifacts/a00_common_db/district_info.csv from the owner's mapping
test-data/09_From_Karan/LGD Codes/LGD_Sheet(F).xlsx, sheet Final (read only): DISTRICT_LGD looked up on the sheet's
STATE + DISTRICT = district_info's STATE + DIST (the NSO codes of the Master List, compared as 2-digit codes).
Module 1 then copies DIST_LGD from district_info.csv into every Master List row it imports (README Module 1, §8
F41). tools/make_district_info.py runs this after rebuilding the file.

Rows of the mapping repeated for one key (e.g. Dehradun / Dehradun(Plains)) must give the same code; a key with two
different codes is not used and is listed. Districts of district_info.csv missing from the mapping keep a blank
DIST_LGD (the owner can type it in the CSV).

Usage:  python tools/add_district_lgd.py [path to the mapping .xlsx]
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from krishi_soft.core import lookups, paths  # noqa: E402
from krishi_soft.core.codes import clean, pad  # noqa: E402

SOURCE = ROOT / "test-data" / "09_From_Karan" / "LGD Codes" / "LGD_Sheet(F).xlsx"
SHEET = "Final"


def read_mapping(source: Path = SOURCE) -> tuple[dict[tuple[str, str], str], list]:
    """(STATE, DISTRICT) -> DISTRICT_LGD of the sheet, and the keys with conflicting codes."""
    df = pd.read_excel(source, sheet_name=SHEET, dtype=str, keep_default_na=False)
    codes: dict[tuple[str, str], set[str]] = {}
    for r in df.to_dict("records"):
        st, d, lgd = clean(r.get("STATE", "")), clean(r.get("DISTRICT", "")), clean(r.get("DISTRICT_LGD", ""))
        if st.isdigit() and d.isdigit() and lgd:
            codes.setdefault((pad(st, 2), pad(d, 2)), set()).add(lgd.removesuffix(".0"))
    conflicts = sorted(k for k, v in codes.items() if len(v) > 1)
    return {k: next(iter(v)) for k, v in codes.items() if len(v) == 1}, conflicts


def build(source: Path = SOURCE) -> dict[str, list]:
    mapping, conflicts = read_mapping(source)
    res = lookups.set_district_lgd(mapping)
    res["conflicts"] = conflicts
    return res


if __name__ == "__main__":
    out = build(Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE)
    print(f"{paths.district_info_file()}: DIST_LGD filled for {len(out['filled'])} districts")
    for what in ("not_found", "not_in_file", "conflicts"):
        if out[what]:
            print(f"  {what}: {', '.join('/'.join(k) for k in out[what])}")
