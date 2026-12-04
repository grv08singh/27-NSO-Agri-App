"""Validation rules (ported from test-data/07_Validation/c04_datavalidation.py).

Each rule: fn(row, ctx) -> list of (ERROR_FIELD, ERROR). Add a rule = write a function + list it in RULES.
`row` = one schedule: RC7 fields + Block 5.1 (WEIGHT, NETWEIGHT) + Block 9.1 SRL 1 (CROPCOND, AFF)
+ Block 10 (L1, L2) + _MISSING (tables absent). `ctx` = RuleContext.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from krishi_soft.core.codes import clean, strip_zeros
from krishi_soft.core.schedule_rules import aff_codes, num, out_of_sync

Issue = tuple[str, str]


@dataclass
class RuleContext:
    max_weight: float | None          # crop_info MAX_WEIGHT for this STATE + SEASON + CROPCODE
    min_weight: float | None = None   # used only if crop_info gets a MIN_WEIGHT column


def missing_blocks(row: dict, ctx: RuleContext) -> list[Issue]:
    return [(t, f"{t} row missing" + (" (SRL 1)" if t == "Sch20Block9P1" else "")) for t in row.get("_MISSING", [])]


def above_max(row: dict, ctx: RuleContext) -> list[Issue]:
    net = num(row.get("NETWEIGHT"))
    if ctx.max_weight is not None and net is not None and net >= ctx.max_weight:
        return [("NETWEIGHT", f"NETWEIGHT {clean(row.get('NETWEIGHT'))} is at or above the maximum "
                              f"{ctx.max_weight:g}")]
    return []


def below_min(row: dict, ctx: RuleContext) -> list[Issue]:
    net = num(row.get("NETWEIGHT"))
    if (ctx.min_weight is not None and net is not None and net < ctx.min_weight
            and strip_zeros(row.get("CROPCOND")) != "4"):
        return [("NETWEIGHT", f"NETWEIGHT {clean(row.get('NETWEIGHT'))} is below the minimum {ctx.min_weight:g}")]
    return []


def poor_crop_no_cause(row: dict, ctx: RuleContext) -> list[Issue]:
    cond, codes = strip_zeros(row.get("CROPCOND")), aff_codes(row.get("AFF"))
    if cond in ("3", "4") and codes and all(c == "0" for c in codes):
        return [("CROPCOND/AFF", f"crop condition {cond} (below normal / destroyed) but affected-by is 0")]
    return []


def good_crop_affected(row: dict, ctx: RuleContext) -> list[Issue]:
    cond, codes = strip_zeros(row.get("CROPCOND")), aff_codes(row.get("AFF"))
    if cond in ("1", "2") and any(c != "0" for c in codes):
        return [("CROPCOND/AFF", f"crop condition {cond} (good / normal) but affected-by is {clean(row.get('AFF'))}")]
    return []


def rejected(row: dict, ctx: RuleContext) -> list[Issue]:
    return [("REJ", "schedule marked rejected (REJ = 1)")] if strip_zeros(row.get("REJ")) == "1" else []


def rc7_out_of_sync(row: dict, ctx: RuleContext) -> list[Issue]:
    if row.get("_MISSING"):
        return []                       # values unknown; missing_blocks already reports it
    return out_of_sync(row, clean(row.get("STAT")))


RULES: list[Callable[[dict, RuleContext], list[Issue]]] = [
    missing_blocks, above_max, below_min, poor_crop_no_cause, good_crop_affected, rejected, rc7_out_of_sync,
]


def run_rules(row: dict, ctx: RuleContext) -> list[Issue]:
    out: list[Issue] = []
    for rule in RULES:
        out.extend(rule(row, ctx))
    return out
