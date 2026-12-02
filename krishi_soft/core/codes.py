"""Code helpers: cleaning cell values, zero stripping, 4-digit crop code, CROP_CD."""
from __future__ import annotations

import math
import re
import unicodedata

_INT_FLOAT = re.compile(r"^(\d+)\.0+$")


def clean(value) -> str:
    """Any cell value -> trimmed string ('' for None / NaN). '12.0' -> '12'."""
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        if value.is_integer():
            return str(int(value))
    s = str(value).strip()
    if s.lower() in ("nan", "none", "<na>"):
        return ""
    m = _INT_FLOAT.match(s)
    return m.group(1) if m else s


def strip_zeros(value) -> str:
    """'01' -> '1', '0' -> '0', '' -> ''. Non-numeric text keeps its characters."""
    s = clean(value)
    if s == "":
        return ""
    if s.isdigit():
        return str(int(s))
    return s.lstrip("0") or "0"


def pad(value, width: int) -> str:
    """'1' -> '01' (numeric codes only); blank stays blank."""
    s = clean(value)
    return s.zfill(width) if s.isdigit() else s


def crop4(value) -> str:
    """Crop code always 4 digits: '623' -> '0623'."""
    return pad(value, 4)


def crop_cd(code) -> str:
    """CROP_CD = first 2 digits of the 4-digit crop code: '0311' -> '03', '1400' -> '14'.

    Owner decision 2026-11-28 (README F15): always 2 digits, zero-padded, as in crop_info.csv.
    """
    s = crop4(code)
    return s[:2] if s.isdigit() and len(s) == 4 else ""


_INVISIBLE = dict.fromkeys(map(ord, "​‌‍⁠﻿­"))   # zero-width / soft hyphen


def name_key(value) -> str:
    """A name as compared (README §8 F43): Unicode NFC, invisible characters dropped, no spaces, upper case —
    'Uttar Pradesh' == 'UTTARPRADESH'; Hindi spelt with a nukta letter or letter + nukta, or with a zero-width
    joiner, compares equal."""
    s = unicodedata.normalize("NFC", clean(value)).translate(_INVISIBLE)
    return "".join(s.upper().split())


def code_eq(a, b) -> bool:
    """Codes equal ignoring leading zeros ('01' == '1')."""
    return strip_zeros(a) == strip_zeros(b)
