"""Build artifacts/a00_common_db/district_info.csv from the Master List workbooks in Import_MasterList (every
sub-folder, _Processed too), then fill DIST_LGD from LGD_Sheet(F).xlsx (tools/add_district_lgd.py). README §4.4,
§8 F42.

Columns (owner, 2026-12-02) and the Master List column each is taken from (lookups.DISTRICT_INFO_FROM_ML):
  STATE <- STATE, STATE_SHORT <- SHORTSTATE, STATE_NM <- STATENAME, STATE_HNM <- HSTATENAME,
  RO <- ROCODE, RO_NM <- RONAME, RO_HNM <- HRONAME, SRO <- SROCODE, SRO_NM <- SRONAME, SRO_HNM <- HSRONAME,
  DIST <- DISTRICT, DIST_NM <- DISTRICTNAME, DIST_HNM <- HDISTRICTNAME, then DIST_LGD.
One row per STATE + DIST (2-digit); STATE comes from EXPTID when the sheet has none (as Module 1). Each value is
the most used one (lookups.district_rows); the values seen with more than one spelling are listed.

Rows of the present file are replaced. A district that no Master List has keeps its present row, a DIST_LGD
typed in the present file stays for a district the LGD sheet lacks, and a row saved in Module 1.2 Edit Districts
(it has a TIMESTAMP) is kept exactly as it is, its DIST_LGD too. The present file may be of the earlier layout
(STATENAME, DISTRICT, DISTRICTNAME, HDISTRICTNAME).

Usage:  python tools/make_district_info.py [Master List folder] [LGD mapping .xlsx]
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from krishi_soft.core import lookups, paths  # noqa: E402
from krishi_soft.core.codes import clean, pad  # noqa: E402
from krishi_soft.core.csv_store import read_csv_str, write_csv_atomic  # noqa: E402
from krishi_soft.core.uid import state_from_exptid  # noqa: E402
from krishi_soft.modules.m01_master_list.reader import read_sheets  # noqa: E402
from tools import add_district_lgd  # noqa: E402

COLUMNS = lookups.DISTRICT_INFO_COLUMNS + [lookups.INFO_TIMESTAMP]
# a present file of the earlier layout: new column <- earlier column (used when the new one is absent or blank)
EARLIER = {"STATE_NM": "STATENAME", "DIST": "DISTRICT", "DIST_NM": "DISTRICTNAME", "DIST_HNM": "HDISTRICTNAME"}


def master_list_files(folder: Path) -> list[Path]:
    """Every Master List file below folder, the processed sub-folder included (no Office lock files)."""
    files = {f for pat in paths.import_patterns("masterlist") for f in folder.rglob(pat)}
    return sorted(f for f in files if f.is_file() and not f.name.startswith("~$"))


def read_master_lists(files: list[Path], log=print) -> pd.DataFrame:
    """The Master List columns district_info.csv needs, every sheet of every file (all strings)."""
    want = list(lookups.DISTRICT_INFO_FROM_ML.values()) + ["EXPTID"]
    frames = []
    for i, f in enumerate(files, 1):
        log(f"  [{i}/{len(files)}] {f}")
        try:
            sheets, _skipped = read_sheets(f)
        except Exception as e:                                 # unreadable / locked file
            log(f"    not read: {e}")
            continue
        frames += [s.data.reindex(columns=want, fill_value="") for s in sheets]
    d = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=want)
    no_state = d["STATE"].map(clean) == ""
    d.loc[no_state, "STATE"] = d.loc[no_state, "EXPTID"].map(state_from_exptid)
    return d


def present_rows(path: Path) -> pd.DataFrame:
    """The present district_info.csv in DISTRICT_INFO_COLUMNS (earlier layout read through EARLIER)."""
    df = read_csv_str(path)
    df = df.rename(columns={c: c.strip().upper() for c in df.columns})
    df = df.loc[:, ~df.columns.duplicated()]
    out = pd.DataFrame(index=df.index)
    for c in COLUMNS:
        own = df[c].map(clean) if c in df.columns else pd.Series("", index=df.index)
        if not (own != "").any() and EARLIER.get(c) in df.columns:
            own = df[EARLIER[c]].map(clean)
        out[c] = own
    out["STATE"] = out["STATE"].map(lambda v: pad(v, 2))
    out["DIST"] = out["DIST"].map(lambda v: pad(v, 2))
    return out


def build(folder: Path | None = None, lgd_source: Path = add_district_lgd.SOURCE, log=print) -> dict:
    folder = folder or paths.import_masterlist_dir()
    path = paths.district_info_file()
    files = master_list_files(folder)
    rows, conflicts = lookups.district_rows(read_master_lists(files, log))
    old = present_rows(path) if path.exists() else pd.DataFrame(columns=COLUMNS)
    old_keys = list(zip(old["STATE"], old["DIST"]))
    typed = {k: v for k, v in zip(old_keys, old[lookups.DIST_LGD]) if v}
    rows[lookups.DIST_LGD] = [typed.get(k, "") for k in zip(rows["STATE"], rows["DIST"])]
    rows[lookups.INFO_TIMESTAMP] = ""
    edited = {k for k, t in zip(old_keys, old[lookups.INFO_TIMESTAMP]) if t}       # saved in Module 1.2: as they are
    rows = rows[[k not in edited for k in zip(rows["STATE"], rows["DIST"])]]
    new_keys = set(zip(rows["STATE"], rows["DIST"]))
    kept = old[[k not in new_keys for k in old_keys]].drop_duplicates(lookups.DISTRICT_KEY)
    table = pd.concat([rows, kept], ignore_index=True).sort_values(lookups.DISTRICT_KEY, kind="stable")
    write_csv_atomic(table[COLUMNS].fillna(""), path)
    res = add_district_lgd.build(lgd_source)
    res.update(files=files, districts=len(table), from_master_lists=len(rows),
               kept=[k for k in zip(kept["STATE"], kept["DIST"]) if k not in edited],
               edited_kept=sorted(edited), spellings=conflicts)
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")        # Hindi names on a Windows console
    args = [Path(a) for a in sys.argv[1:]]
    out = build(args[0] if args else None, args[1] if len(args) > 1 else add_district_lgd.SOURCE)
    print(f"{paths.district_info_file()}: {out['districts']} districts ({out['from_master_lists']} from "
          f"{len(out['files'])} Master List files); DIST_LGD filled for {len(out['filled'])}")
    if out["edited_kept"]:
        print(f"  kept as saved in Module 1.2: {', '.join('/'.join(k) for k in out['edited_kept'])}")
    if out["kept"]:
        print(f"  kept from the present file (in no Master List): {', '.join('/'.join(k) for k in out['kept'])}")
    for what in ("not_found", "not_in_file", "conflicts"):
        if out[what]:
            print(f"  DIST_LGD {what}: {', '.join('/'.join(k) for k in out[what])}")
    if out["spellings"]:
        print(f"  {len(out['spellings'])} values spelt differently in the Master Lists (the first one is used):")
        for c in out["spellings"]:
            print(f"    STATE {c['STATE']}, {c['LEVEL']}: {c['COLUMN']} = {c['USED']}  (also {c['ALSO']})")
