"""UID builders (README §4.3). Both forms produce e.g. '33_2026_1_1_1400_1_1_1'."""
from __future__ import annotations

from typing import Mapping

from krishi_soft.core.codes import clean, crop4, strip_zeros
from krishi_soft.core.years import label_from_rc7_yr, normalize_label, uid_token

ML_PARTS = ["STATE", "YEAR", "SEASONCODE", "SAMPLE", "CROPCODE", "DISTRICT", "SELORDER", "EXPT"]
RC7_PARTS = ["STAT", "YR", "SESON", "ST", "CROPCODE", "DIST", "VILL", "EXPNO"]


def _join(state, year_label, season, sample, crop, district, village, expt) -> str:
    if not year_label:
        return ""
    parts = [strip_zeros(state), uid_token(year_label), strip_zeros(season), strip_zeros(sample),
             crop4(crop), strip_zeros(district), strip_zeros(village), strip_zeros(expt)]
    return "" if any(p == "" for p in parts) else "_".join(parts)


def ml_uid(row: Mapping) -> str:
    """UID of a Master List row ('' if a part is missing)."""
    g = lambda k: row.get(k, "")
    return _join(g("STATE"), normalize_label(g("YEAR")), g("SEASONCODE"), g("SAMPLE"), g("CROPCODE"),
                 g("DISTRICT"), g("SELORDER"), g("EXPT"))


def schedule_uid(row: Mapping) -> str:
    """UID of a Sch20RC7 row ('' if a part is missing). CROPCODE must already be set from EXPTID."""
    g = lambda k: row.get(k, "")
    return _join(g("STAT"), label_from_rc7_yr(g("YR")), g("SESON"), g("ST"), g("CROPCODE"),
                 g("DIST"), g("VILL"), g("EXPNO"))


def cropcode_from_exptid(exptid) -> str:
    """Characters 8-11 (1-based) of EXPTID: '133010114001' -> '1400'."""
    s = clean(exptid)
    return s[7:11] if len(s) >= 11 else ""


def state_from_exptid(exptid) -> str:
    """Characters 2-3 of EXPTID (sample, STATE, district, selorder, crop, expt)."""
    s = clean(exptid)
    return s[1:3] if len(s) == 12 and s.isdigit() else ""


def missing_parts(row: Mapping, parts: list[str]) -> list[str]:
    return [p for p in parts if clean(row.get(p, "")) == ""]


def invalid_parts(row: Mapping, parts: list[str]) -> list[str]:
    """Non-blank UID parts that are not plain numbers (year parts are checked elsewhere)."""
    out = []
    for p in parts:
        if p in ("YEAR", "YR"):
            continue
        v = clean(row.get(p, ""))
        if v and not v.isdigit():
            out.append(f"{p}='{v}'")
    return out
