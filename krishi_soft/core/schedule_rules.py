"""Field-sync rules between the blocks and Sch20RC7 (README §4.6), ported from c04_datavalidation.py.

Used by Module 5 (after an edit) and Module 6.1 (rc7_out_of_sync check).
"""
from __future__ import annotations

import math

import pandas as pd

from krishi_soft.core.codes import clean, crop4, pad, strip_zeros

TYPED_NET = {"3000", "2400"}         # crops whose net weight is typed, not computed
EDITABLE_SYNC = ["WEIGHT", "NETWEIGHT", "CROPCOND", "AFF", "L1", "L2"]
RC7_SYNC = ["QTYG", "QTYP", "CROPCON", "AFFECT"]


def num(v) -> float | None:
    try:
        return float(clean(v))
    except (TypeError, ValueError):
        return None


def fmt(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return f"{f:.0f}" if f.is_integer() else f"{f}"


def same(a, b) -> bool:
    """Equal as numbers (ignoring float noise like 6.175000000000001) or else as text."""
    a, b = clean(a), clean(b)
    na, nb = num(a), num(b)
    if na is not None and nb is not None:
        return math.isclose(na, nb, rel_tol=1e-9, abs_tol=1e-6)
    return a == b


def aff_codes(value) -> list[str]:
    """Block 9 'affected by' may hold several codes: '3,4' -> ['3', '4']."""
    return [strip_zeros(p) for p in clean(value).replace(";", ",").split(",") if clean(p)]


def first_aff(value) -> str:
    """RC7 AFFECT keeps the first code of Block 9 AFF (seen in the sample data: '4,9' -> '4')."""
    codes = aff_codes(value)
    return codes[0] if codes else ""


def is_potato_21(crop: str, state: str) -> bool:
    return crop4(crop) == "2000" and pad(state, 2) == "21"


def after_edit(row: dict, field: str, state_code: str) -> dict:
    """Values after `field` changed (old form's AfterUpdate). row has CROPCODE, WEIGHT, NETWEIGHT, L1, L2,
    CROPCOND, AFF, QTYG, QTYP, CROPCON, AFFECT."""
    r = dict(row)
    crop = crop4(r.get("CROPCODE", ""))
    if field in ("WEIGHT", "L1", "L2"):
        if field != "WEIGHT" and not is_potato_21(crop, state_code):
            return r
        w = num(r.get("WEIGHT"))
        if crop in TYPED_NET:
            r["QTYG"] = r.get("WEIGHT", "")
            r["QTYP"] = r.get("NETWEIGHT", "")
        elif is_potato_21(crop, state_code):
            l1, l2 = num(r.get("L1")), num(r.get("L2"))
            net = w * 10 / (l1 + l2) * 1000 if None not in (w, l1, l2) and (l1 + l2) else None
            r["NETWEIGHT"] = r["QTYP"] = "" if net is None else fmt(round(net))
        else:
            r["QTYG"] = r.get("WEIGHT", "")
            r["NETWEIGHT"] = r["QTYP"] = "" if w is None else fmt(round(w * 1000, 3))
    elif field == "NETWEIGHT":
        r["QTYP"] = r.get("NETWEIGHT", "")
    elif field == "CROPCOND":
        r["CROPCON"] = r.get("CROPCOND", "")
    elif field == "AFF":
        r["AFFECT"] = first_aff(r.get("AFF", ""))
    return r


def out_of_sync(row: dict, state_code: str) -> list[tuple[str, str]]:
    """(RC7 field, message) for every RC7 value that does not follow its block value."""
    out = []
    pairs = [("QTYP", "NETWEIGHT"), ("CROPCON", "CROPCOND"), ("AFFECT", "AFF")]
    if not is_potato_21(row.get("CROPCODE", ""), state_code):
        pairs.insert(0, ("QTYG", "WEIGHT"))
    for rc7_field, block_field in pairs:
        expected = first_aff(row.get(block_field)) if block_field == "AFF" else row.get(block_field)
        if not same(row.get(rc7_field), expected):
            out.append((rc7_field, f"RC7 {rc7_field} = '{clean(row.get(rc7_field))}' but block "
                                   f"{block_field} = '{clean(row.get(block_field))}'"))
    return out
