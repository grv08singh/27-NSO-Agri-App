"""Agricultural year forms (README §4.1).

label      '2025-26'  canonical: folders, file names, dropdowns, Master List YEAR
uid token  '2026'     end year, used inside UIDs
RC7 YR     2025       start year, as stored in Sch20RC7.YR
"""
from __future__ import annotations

import re

from krishi_soft.core.codes import clean

_LABEL = re.compile(r"(?<!\d)(\d{4}|\d{2})\s*-\s*(\d{4}|\d{2})(?!\d)")


def _make(start: int, end: int) -> str | None:
    if end != (start + 1) % 100 and end != start + 1:
        return None
    return f"{start}-{(start + 1) % 100:02d}"


def normalize_label(text) -> str | None:
    """'2025-26', '2025-2026', '25-26' -> '2025-26'; anything else -> None."""
    m = _LABEL.fullmatch(clean(text))
    return _from_match(m) if m else None


def year_from_filename(name: str) -> str | None:
    """Year label written in a file name ('ML_2.0_AP_2025-26.xlsx', 'MASTER_LIST_25-26_Zaid.xlsx')."""
    for m in _LABEL.finditer(name):
        label = _from_match(m)
        if label:
            return label
    return None


def _from_match(m: re.Match) -> str | None:
    a, b = m.group(1), m.group(2)
    start = int(a) if len(a) == 4 else 2000 + int(a)
    end = int(b)
    if len(b) == 4:
        return _make(start, end) if end == start + 1 else None
    return _make(start, end)


def label_from_rc7_yr(yr) -> str | None:
    """RC7 YR (start year, e.g. 2025) -> '2025-26'."""
    s = clean(yr)
    if not s.isdigit() or len(s) != 4:
        return None
    start = int(s)
    return f"{start}-{(start + 1) % 100:02d}"


def shift_label(label: str, years: int) -> str:
    """'2025-26', -1 -> '2024-25' (previous agricultural year); +1 -> '2026-27'."""
    start = int(label[:4]) + years
    return f"{start}-{(start + 1) % 100:02d}"


def uid_token(label: str) -> str:
    """'2025-26' -> '2026' (end year)."""
    return str(int(label[:4]) + 1)
