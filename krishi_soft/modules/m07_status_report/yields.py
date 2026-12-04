"""7.3 Annexures — the 5-year yields of every crop of the season, shown, filled in and edited on that page before
the annexures are made (owner, 2026-12-04, README Module 7.3, §8 F51 – F53; 7.4 Charts reads the same files but
has no data entry, F53).

Per crop (2-digit CROP_CD of the season in the Master List, as Annex-XXV) and per year (the selected year and the 4
before) the lines of Annex-XXV: ICS **Central**, **State**, **Pooled** (Combined for cotton) yield and the **CES**
yield, each typed as 1000, 1000(5.20) (yield with % S.E.) or NA. They are read from and saved to **All_Crops.csv of
that year** (a06_2_Estimates/<State>/<Year>/<Season>/) — the file 6.3 (5-year table), 6.4 (previous-year yield,
CES), 6.5, 7.3 (Annex-XXV) and 7.4 read, so typed values are used everywhere next time. Saved as 6.3 saves typed
years: an ICS line -> YIELD, PCT_SE, VARIANCE, SE of its estimate row with SOURCE 'entered in 7.3'; CES ->
CES_yield, CES_%SE of every estimate row of the crop that year. An ICS yield computed by 6.4 (or the 6.2 cotton run)
is shown but cannot be typed over (locked)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from krishi_soft.core.codes import clean, pad
from krishi_soft.core.years import shift_label
from krishi_soft.modules.m06_estimates import cotton, store
from krishi_soft.modules.m06_estimates.info import parse_with_se, variance_of, with_se
from krishi_soft.modules.m06_estimates.selection import is_cotton
from krishi_soft.modules.m07_status_report import inputs
from krishi_soft.modules.m07_status_report.report import YEARS

CENTRAL, STATE, POOLED, CES = "Central", "State", "Pooled", "CES"
LINES = (CENTRAL, STATE, POOLED, CES)                 # the lines of a crop in Annex-XXV
ICS_LINES = (CENTRAL, STATE, POOLED)


@dataclass
class CropLine:
    crop_cd: str                                  # 2-digit, as in All_Crops.csv
    name: str
    pooled: str                                   # the estimate row of the Pooled line: Pooled (Combined for cotton)

    def sample(self, line: str) -> str:
        return self.pooled if line == POOLED else line


@dataclass
class YieldTable:
    state: str
    year: str
    season: str
    season_name: str
    state_code: str
    years: list[str]                              # oldest first (as the charts)
    crops: list[CropLine]
    values: dict[tuple[str, str, str], str] = field(default_factory=dict)   # (crop_cd, year, line) -> "1000(5.20)"
    locked: set[tuple[str, str, str]] = field(default_factory=set)          # ICS lines computed in Module 6


def _row(df, season: str, c: CropLine, line: str) -> dict:
    """The estimate row of an ICS line; Pooled falls back to Combined (cotton), as Annex-XXV (report.yield_rows)."""
    r = store.crop_row(df, season, c.crop_cd, c.sample(line))
    if not r and line == POOLED:
        r = store.crop_row(df, season, c.crop_cd, cotton.SAMPLE)
    return r


def _computed(row: dict) -> bool:
    return bool(clean(row.get("YIELD", ""))) and not clean(row.get("SOURCE", "")).startswith("entered")


def load(state: str, year: str, season: str) -> YieldTable:
    ctx = inputs.context(state, year, season)
    years = [shift_label(year, -k) for k in range(YEARS)][::-1]
    crops = [CropLine(pad(str(c.code), 2), c.name, cotton.SAMPLE if is_cotton(c.name) else POOLED) for c in ctx.crops]
    t = YieldTable(state, year, ctx.season, ctx.season_name, pad(str(ctx.state_code), 2), years, crops)
    for y in years:
        df = store.all_crops(state, y, ctx.season_name)
        for c in crops:
            for line in ICS_LINES:
                r = _row(df, ctx.season, c, line) if not df.empty else {}
                t.values[(c.crop_cd, y, line)] = with_se(r.get("YIELD", ""), r.get("PCT_SE", "")) if r else ""
                if r and _computed(r):
                    t.locked.add((c.crop_cd, y, line))
            t.values[(c.crop_cd, y, CES)] = with_se(*store.ces_of(df, ctx.season, c.crop_cd, POOLED)) \
                if not df.empty else ""
    return t


def check(t: YieldTable, typed: dict[tuple[str, str, str], str]) -> dict[tuple[str, str, str], tuple[str, str]]:
    """typed {(crop_cd, year, line): text} -> {(crop_cd, year, line): (yield, % S.E.)} of the values that changed.
    ValueError listing every value that cannot be read (nothing is saved then). Locked lines are ignored."""
    names = {c.crop_cd: c.name for c in t.crops}
    changes, bad = {}, []
    for key, text in typed.items():
        if key in t.locked:
            continue
        cd, y, line = key
        try:
            value = parse_with_se(text)
        except ValueError:
            bad.append(f"{names.get(cd, cd)} {y} {line}: '{clean(text)}'")
            continue
        old = t.values.get(key, "")
        if with_se(*value) != old and not (value == ("", "") and not old):
            changes[key] = value
    if bad:
        raise ValueError("Type a yield as 1000, 1000(5.20) (with % S.E.) or NA — these cannot be read:\n"
                         + "\n".join(bad))
    return changes


def save(t: YieldTable, changes: dict, source: str) -> int:
    """Write the changed values into All_Crops.csv of their year (`source` = 'entered in 7.3');
    returns the number of values saved."""
    by_year: dict[str, list[dict]] = {}
    lines = {c.crop_cd: c for c in t.crops}
    new_rows: dict[tuple[str, str], set[str]] = {}        # (crop_cd, year) -> samples written in this save
    for (cd, y, line), (val, se) in sorted(changes.items(), key=lambda kv: kv[0][2] == CES):   # CES last
        c = lines[cd]

        def base(sample: str) -> dict:
            code = store.SAMPLE_CODES.get(sample, cotton.SAMPLE_CODE if sample == cotton.SAMPLE else sample)
            return {"ID": store.make_id(t.state_code, y, t.season, code, cd), "STATE_CODE": t.state_code,
                    "STATE": t.state, "YEAR": y, "SEASON_CODE": t.season, "SEASON": t.season_name,
                    "SAMPLE_CODE": code, "SAMPLE": sample, "CROP_CD": cd, "CROP_NM": c.name}
        rows = by_year.setdefault(y, [])
        if line == CES:
            df = store.all_crops(t.state, y, t.season_name)
            samples = set(store.crop_rows(df, t.season, cd)["SAMPLE"]) if not df.empty else set()
            for s in sorted(samples | new_rows.get((cd, y), set()) | {c.pooled}):
                rows.append({**base(s), store.CES_YIELD: val, store.CES_PCT_SE: se})
        else:
            new_rows.setdefault((cd, y), set()).add(c.sample(line))
            var = variance_of(val, se)
            rows.append({**base(c.sample(line)), "YIELD": val, "PCT_SE": se,
                         "VARIANCE": var if var is not None else "",
                         "SE": round(math.sqrt(var), 2) if var is not None else "", "SOURCE": source})
    for y, rows in by_year.items():
        store.update_crop_rows(t.state, y, t.season_name, rows)
    return len(changes)
