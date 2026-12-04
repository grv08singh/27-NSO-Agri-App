"""Experiments of a Module 6 selection: Master List rows (planned) + Sch20RC7 (Access table `estimate`).

Receipt status (STAGIN / REJ) comes from the imported Sch20RC7 so missed, lost and rejected schedules are
counted; the values used for the estimate (QTYP, STYPE, IRR ... ) come only from the validated Sch20RC7
(artifacts/a06_1_Validation/.../validated). README §6 Module 6, decision E3.
"""
from __future__ import annotations

import pandas as pd

from krishi_soft.core import repo
from krishi_soft.core.codes import clean, crop4, strip_zeros

# Access `estimate query final` field <- Sch20RC7 field
VALUE_FIELDS = {"NETWEIGHT": "QTYP", "SEEDTYPE": "STYPE", "IFAPPLIED": "IRR", "FERTAPPLIED": "FERTC",
                "MANRAPPLIED": "MANUR", "PESTAPPLIED": "PEST", "CROPCOND": "CROPCON", "AFF": "AFFECT"}
EXPERIMENT_COLUMNS = ["SEASONCODE", "SAMPLE", "CROPCODE", "CROPNAME", "DISTRICT", "DISTRICTNAME", "SELORDER", "EXPT",
                      "RECEIVED", "INSPSTATE", "REJ", "VALIDATED", "HARVESTED"] + list(VALUE_FIELDS) + ["UID"]


def experiments(state: str, year: str, season: str, samples, crops) -> pd.DataFrame:
    """One row per planned experiment of the selection (EXPERIMENT_COLUMNS, all strings).

    HARVESTED = 'Yes' when the schedule is validated and harvested (STAGIN 1) — the rows the estimate uses
    (Access `central harvest` -> `estimate1`: INSPSTATE = 1, REJ is not looked at).
    """
    ml = repo.load_masterlist(state, year)
    if ml.empty:
        return pd.DataFrame(columns=EXPERIMENT_COLUMNS)
    samples = {strip_zeros(s) for s in samples}
    crops = {crop4(c) for c in crops}
    m = ml[(ml["SEASONCODE"].map(strip_zeros) == strip_zeros(season)) & ml["SAMPLE"].map(strip_zeros).isin(samples)
           & ml["CROPCODE"].map(crop4).isin(crops)].copy()
    imp = repo.load_rc7(state, year).drop_duplicates("UID", keep="last")
    val = repo.load_rc7(state, year, stage="validated").drop_duplicates("UID", keep="last")
    status = imp.reindex(columns=["UID", "STAGIN", "REJ"], fill_value="").set_index("UID") if not imp.empty \
        else pd.DataFrame(columns=["STAGIN", "REJ"])
    values = val.reindex(columns=["UID"] + list(VALUE_FIELDS.values()), fill_value="").set_index("UID") if not val.empty \
        else pd.DataFrame(columns=list(VALUE_FIELDS.values()))
    out = pd.DataFrame({
        "SEASONCODE": m["SEASONCODE"].map(strip_zeros), "SAMPLE": m["SAMPLE"].map(strip_zeros),
        "CROPCODE": m["CROPCODE"].map(crop4), "CROPNAME": m["CROPNAME"].map(clean),
        "DISTRICT": m["DISTRICT"].map(clean), "DISTRICTNAME": m["DISTRICTNAME"].map(clean),
        "SELORDER": m["SELORDER"].map(clean), "EXPT": m["EXPT"].map(clean), "UID": m["UID"]})
    out["RECEIVED"] = out["UID"].isin(status.index).map({True: "Yes", False: "No"})
    out["INSPSTATE"] = out["UID"].map(status["STAGIN"]).fillna("").map(strip_zeros) if len(status) else ""
    out["REJ"] = out["UID"].map(status["REJ"]).fillna("").map(strip_zeros) if len(status) else ""
    out["VALIDATED"] = out["UID"].isin(values.index).map({True: "Yes", False: "No"})
    for f, src in VALUE_FIELDS.items():
        out[f] = out["UID"].map(values[src]).fillna("").map(clean) if len(values) else ""
    harvested = (out["VALIDATED"] == "Yes") & (out["INSPSTATE"] == "1")
    out["HARVESTED"] = harvested.map({True: "Yes", False: "No"})
    key = lambda s: pd.to_numeric(s, errors="coerce").fillna(9999) if s.name != "CROPCODE" else s
    out = out.sort_values(["SAMPLE", "CROPCODE", "DISTRICT", "SELORDER", "EXPT"], key=key)
    return out.reindex(columns=EXPERIMENT_COLUMNS).reset_index(drop=True)


# Basic Data (BD) = form 'estimate' ("ESTIMATE BD"): column -> caption, in the form's order
BD_CAPTIONS = {"SEASONCODE": "SEASON", "CROPCODE": "CROP", "CROPNAME": "CROPNAME", "SAMPLE": "SAMPLE",
               "STATE": "STATE", "DISTRICT": "DISTRICT", "DISTRICTNAME": "DISTRICTNAME", "SELORDER": "O/S",
               "EXPT": "EXPT", "INSPSTATE": "INSPSTATE", "REJ": "REJ", "NETWEIGHT": "NETWEIGHT", "SEEDTYPE": "SEED",
               "IFAPPLIED": "irr", "FERTAPPLIED": "FERT", "MANRAPPLIED": "MANR", "PESTAPPLIED": "PEST",
               "CROPCOND": "COND", "AFF": "AFF", "AFF_CHECK": "AFF/COND check", "VALIDATED": "VALIDATED",
               "HARVESTED": "USED"}


def basic_data(exp: pd.DataFrame, state_code: str) -> pd.DataFrame:
    """The BD page: Access form columns + the form's AFF / COND check (FALSE: AFF 0 with COND 3 or 4, or AFF > 0
    with COND 1 or 2) + whether the row is validated and used in the estimate."""
    bd = exp.assign(STATE=state_code)
    aff = pd.to_numeric(bd["AFF"], errors="coerce")
    cond = bd["CROPCOND"]
    wrong = ((aff == 0) & cond.isin(["3", "4"])) | ((aff > 0) & cond.isin(["1", "2"]))
    bd["AFF_CHECK"] = ["" if a != a else ("FALSE" if w else "TRUE") for a, w in zip(aff, wrong)]
    return bd[list(BD_CAPTIONS)].reset_index(drop=True)


def harvested(exp: pd.DataFrame) -> pd.DataFrame:
    return exp[exp["HARVESTED"] == "Yes"]


def counts(exp: pd.DataFrame) -> dict[str, int]:
    """Receipt counts of the selection (Access DCounts on table `estimate`)."""
    st, rej = exp["INSPSTATE"], exp["REJ"]
    return {"PLANNED": len(exp), "RECEIVED": int((exp["RECEIVED"] == "Yes").sum()),
            "HARVESTED": int((st == "1").sum()), "MISSED": int((st == "2").sum()), "LOST": int((st == "3").sum()),
            "REJECTED": int((rej == "1").sum()), "ANALYSED": int((exp["HARVESTED"] == "Yes").sum()),
            "NOT_VALIDATED": int(((st == "1") & (exp["VALIDATED"] != "Yes")).sum())}


class NotValidated(ValueError):
    """Some received schedules of the selection are not validated yet (no estimate before Module 6.1)."""


def require_validated(exp: pd.DataFrame, what: str) -> None:
    """An estimate is made only when every received schedule of the selection is validated (Module 6.1): raises
    NotValidated naming the schedules still to validate (README §6 Module 6, decision E21)."""
    todo = exp[(exp["RECEIVED"] == "Yes") & (exp["VALIDATED"] != "Yes")]
    if todo.empty:
        return
    by = todo.groupby(["SAMPLE", "CROPCODE"]).size()
    detail = ", ".join(f"{n} of crop code {c} (sample {s})" for (s, c), n in by.items())
    raise NotValidated("Validate all schedules of the selected crop before preparing the estimate."
                     f"\n\n{len(todo)} received schedule(s) of {what} are not validated: {detail}.\n\n"
                     "Run Module 6.1 (Validate Schedules) for this season, sample(s) and crop; correct the "
                     "schedules that fail (Module 5) or ignore their errors, then come back.")
