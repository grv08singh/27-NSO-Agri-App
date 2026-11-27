"""Module 5 — View and Edit Schedules (README §6, Module 5)."""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import pandas as pd

from krishi_soft.core import paths, repo
from krishi_soft.core.codes import clean, code_eq, crop4
from krishi_soft.core.repo import ALL_TABLES, RC7
from krishi_soft.core.schedule_rules import after_edit, same
from krishi_soft.modules.m05_view_edit.docx_export import make_docx

# search field -> Master List column
FILTERS = {"SESON": "SEASONCODE", "ST": "SAMPLE", "CROPCODE": "CROPCODE", "DIST": "DISTRICT", "VILL": "SELORDER"}
LIST_COLUMNS = ["UID", "SEASONCODE", "SEASONNAME", "SAMPLE", "CROPCODE", "CROPNAME", "DISTRICT", "DISTRICTNAME",
                "SELORDER", "EXPT", "EXPTID"]
EDITABLE_TABLES = ["Sch20Block5p1", "Sch20Block9P1"]       # Block 5.1 and Block 9.1
NOT_EDITABLE_COLUMNS = {"EXPTID", "SRL", "SRLDESC", "UID", "TIMESTAMP"}
EDIT_LOG_COLUMNS = ["DATE", "UID", "TABLE", "SRL", "FIELD", "OLD", "NEW"]


def search(state: str, year: str, filters: dict[str, str]) -> pd.DataFrame:
    """Master List rows matching the filled filters (codes compared without leading zeros) + RECEIVED."""
    ml = repo.load_masterlist(state, year)
    if ml.empty:
        return pd.DataFrame(columns=LIST_COLUMNS + ["RECEIVED"])
    mask = pd.Series(True, index=ml.index)
    for field, col in FILTERS.items():
        v = clean(filters.get(field, ""))
        if v:
            target = crop4(v) if col == "CROPCODE" else v
            mask &= ml[col].map(lambda x: code_eq(x, target))
    out = ml[mask].reindex(columns=LIST_COLUMNS, fill_value="")
    received = set(repo.load_rc7(state, year).get("UID", pd.Series(dtype=str)))
    return out.assign(RECEIVED=out["UID"].map(lambda u: "Yes" if u in received else "No")).reset_index(drop=True)


def masterlist_row(state: str, year: str, uid: str) -> dict:
    ml = repo.load_masterlist(state, year)
    hit = ml[ml["UID"] == uid]
    return hit.iloc[0].to_dict() if len(hit) else {}


def load_schedule(state: str, year: str, uid: str) -> dict[str, pd.DataFrame]:
    """{table: rows of this UID} for RC7 and every block table that has rows."""
    out = {}
    for t in ALL_TABLES:
        df = repo.load_table(state, year, t)
        if not df.empty and "UID" in df.columns:
            rows = df[df["UID"] == uid].reset_index(drop=True)
            if not rows.empty:
                out[t] = rows
    return out


def editable_columns(table: str, df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in NOT_EDITABLE_COLUMNS] if table in EDITABLE_TABLES else []


def _rule_row(sched: dict[str, pd.DataFrame], cropcode: str) -> dict:
    """Values the field-sync rules need, from RC7, Block 5.1, Block 9.1 (SRL 1) and Block 10."""
    def first(t, srl=None):
        df = sched.get(t, pd.DataFrame())
        if srl is not None and "SRL" in df.columns:
            df = df[df["SRL"].map(clean) == srl]
        return df.iloc[0].to_dict() if len(df) else {}
    rc7, b5, b9, b10 = first(RC7), first("Sch20Block5p1"), first("Sch20Block9P1", "1"), first("Sch20Block10")
    return {"CROPCODE": cropcode, "WEIGHT": b5.get("WEIGHT", ""), "NETWEIGHT": b5.get("NETWEIGHT", ""),
            "CROPCOND": b9.get("CROPCOND", ""), "AFF": b9.get("AFF", ""), "L1": b10.get("L1", ""),
            "L2": b10.get("L2", ""), **{k: rc7.get(k, "") for k in ("QTYG", "QTYP", "CROPCON", "AFFECT")}}


def save_edits(state: str, year: str, uid: str, edited: dict[str, pd.DataFrame]) -> list[dict]:
    """Save edited Block 5.1 / 9.1 rows of one UID, keep RC7 in step (README §4.6), log every change.

    edited = {table: the UID's rows after editing, same order as load_schedule()}. Returns the change list.
    """
    original = load_schedule(state, year, uid)
    if RC7 not in original:
        raise ValueError("This schedule has no Sch20RC7 row; it cannot be edited")
    stamp = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    changes: list[dict] = []
    new = {t: df.copy() for t, df in original.items()}
    for t in EDITABLE_TABLES:
        if t not in edited or t not in original:
            continue
        for i in range(len(original[t])):
            for col in editable_columns(t, original[t]):
                old_v, new_v = clean(original[t].at[i, col]), clean(edited[t].at[i, col])
                if not same(old_v, new_v):
                    new[t].at[i, col] = new_v
                    changes.append({"DATE": stamp, "UID": uid, "TABLE": t,
                                    "SRL": clean(original[t].at[i, "SRL"]) if "SRL" in original[t] else "",
                                    "FIELD": col, "OLD": old_v, "NEW": new_v})
    if not changes:
        return []

    # field-sync rules, applied in the order the fields were changed
    state_code = clean(original[RC7].at[0, "STAT"])
    row = _rule_row(new, clean(original[RC7].at[0, "CROPCODE"]))
    for ch in changes:
        if ch["FIELD"] in ("WEIGHT", "NETWEIGHT") or (ch["FIELD"] in ("CROPCOND", "AFF") and ch["SRL"] in ("", "1")):
            row = after_edit(row, ch["FIELD"], state_code)
    synced = [("Sch20Block5p1", None, "NETWEIGHT")] + [(RC7, None, k) for k in ("QTYG", "QTYP", "CROPCON", "AFFECT")]
    for t, _, col in synced:
        if t in new and col in new[t].columns and not same(new[t].at[0, col], row[col]):
            changes.append({"DATE": stamp, "UID": uid, "TABLE": t, "SRL": "", "FIELD": col,
                            "OLD": clean(new[t].at[0, col]), "NEW": clean(row[col])})
            new[t].at[0, col] = clean(row[col])

    for t in {c["TABLE"] for c in changes}:
        path = repo.schedule_table_file(state, year, t)
        full = repo.load_cached(path)
        rest = full[full["UID"] != uid]
        repo.save(pd.concat([rest, new[t].assign(TIMESTAMP=stamp)], ignore_index=True), path)
    _append_log(paths.edit_log_file(state, year), changes)
    return changes


def _append_log(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    first = not path.exists()
    with open(path, "a", newline="", encoding="utf-8-sig" if first else "utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=EDIT_LOG_COLUMNS)
        if first:
            w.writeheader()
        w.writerows(rows)


def export_docx(state: str, year: str, uid: str) -> Path:
    ml_row = masterlist_row(state, year, uid)
    if not ml_row:
        raise ValueError(f"UID {uid} is not in the Master List of {state} {year}")
    return make_docx(ml_row, load_schedule(state, year, uid), paths.schedule_docx_file(state, year, uid))
