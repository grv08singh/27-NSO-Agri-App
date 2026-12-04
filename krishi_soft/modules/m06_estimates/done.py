"""6.2 - 6.5: which crops are done for a selection and are not to be prepared again until their inputs change
(core/done_log.py; owner, 2026-12-04, README §8 F47). One done_log.csv per season folder (estimates_dir).

step  key (SAMPLES)          inputs (signature)                                     output that must be present
6.2   season + samples       data.experiments of the crop code (validated values)  the crop workbook, its 6.2 sheets
6.3   season + samples       All_Est_Values.csv rows of the CROP_CD (6.2 output)   the crop workbook, sheet IA
6.4   season                 All_Est_Values.csv rows of the CROP_CD (6.2 output)   the crop workbook, its T-test sheets
6.5   season                 All_Crops.csv rows of the CROP_CD, 6.4 columns        the crop workbook, sheet Confidential
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from krishi_soft.core import done_log, paths
from krishi_soft.core.codes import clean, crop4, strip_zeros
from krishi_soft.modules.m06_estimates import data, store

PREPARE, IA, TTEST, CONF = "6.2", "6.3", "6.4", "6.5"
TTEST_COLUMNS = ["YIELD", "PCT_SE", "VARIANCE", "SE", "AREA", "PLANNED", "ANALYSED", "FOLD",
                 "T_PREV", "SIG_PREV", "T_CES", "SIG_CES", "T_CS", "SIG_CS"]      # what 6.4 writes into All_Crops


def samples_key(samples) -> str:
    """'1', '2', '1,2' (as Selection.samples_key)."""
    return ",".join(sorted({strip_zeros(s) for s in samples if strip_zeros(s)},
                           key=lambda s: int(s) if s.isdigit() else 99))


def _log(state: str, year: str, season_name: str) -> Path:
    return paths.estimates_done_file(state, year, season_name)


def _done(state, year, season, season_name, step, samples, crops, sig) -> set[str]:
    """Crops of `crops` recorded as done whose inputs give the same signature now (only recorded ones are hashed)."""
    log = _log(state, year, season_name)
    rec = done_log.recorded(log, step, strip_zeros(season), samples)
    current = {c: sig(c) for c in crops if clean(c) in rec}
    return done_log.done(log, step, strip_zeros(season), samples, current)


# ---------------------------------------------------------------- signatures of the inputs
def prepare_signature(state: str, year: str, season: str, samples, cropcode: str) -> str:
    return done_log.signature(data.experiments(state, year, season, samples, [crop4(cropcode)]))


def estimate_signature(state: str, year: str, season: str, season_name: str, crop_cd: str) -> str:
    """The 6.2 output of a 2-digit crop: its All_Est_Values.csv rows (every sample, every crop-code set)."""
    rows = store.load_estimate_rows(state, year, season_name)
    rows = rows[(rows["SEASON"].map(strip_zeros) == strip_zeros(season)) & (rows["CROP_CD"] == clean(crop_cd))]
    return done_log.signature(rows)


def ttest_signature(state: str, year: str, season: str, season_name: str, crop_cd: str) -> str:
    """The 6.4 output of a crop: the T-test columns of its All_Crops.csv rows."""
    rows = store.crop_rows(store.all_crops(state, year, season_name), strip_zeros(season), crop_cd)
    cols = ["SEASON_CODE", "CROP_CD", "SAMPLE"] + TTEST_COLUMNS
    return done_log.signature(rows.reindex(columns=cols, fill_value="") if len(rows) else pd.DataFrame(columns=cols))


# ---------------------------------------------------------------- done crops (the pages lock them)
def prepared_codes(state, year, season, season_name, samples, codes) -> set[str]:
    sk = samples_key(samples)
    if not sk:
        return set()
    return _done(state, year, season, season_name, PREPARE, sk, codes,
                 lambda c: prepare_signature(state, year, season, samples, c))


def ia_done(state, year, season, season_name, samples, crop_cds) -> set[str]:
    sk = samples_key(samples)
    if not sk:
        return set()
    return _done(state, year, season, season_name, IA, sk, crop_cds,
                 lambda c: estimate_signature(state, year, season, season_name, c))


def ttest_done(state, year, season, season_name, crop_cds) -> set[str]:
    return _done(state, year, season, season_name, TTEST, "", crop_cds,
                 lambda c: estimate_signature(state, year, season, season_name, c))


def confidential_done(state, year, season, season_name, crop_cds) -> set[str]:
    return _done(state, year, season, season_name, CONF, "", crop_cds,
                 lambda c: ttest_signature(state, year, season, season_name, c))


# ---------------------------------------------------------------- record (called by the steps after saving)
def mark_prepared(state, year, sel, workbook: Path, sheets: list[str]) -> None:
    crops = {c: prepare_signature(state, year, sel.season, sel.samples, c) for c in sel.crops}
    done_log.record(_log(state, year, sel.season_name), PREPARE, sel.season, sel.samples_key, crops, workbook, sheets)


def mark_ia(state, year, season, season_name, samples, crop_cd, workbook: Path, sheet: str) -> None:
    done_log.record(_log(state, year, season_name), IA, strip_zeros(season), samples_key(samples),
                    {crop_cd: estimate_signature(state, year, season, season_name, crop_cd)}, workbook, [sheet])


def mark_ttest(state, year, season, season_name, crop_cd, workbook: Path, sheets: list[str]) -> None:
    done_log.record(_log(state, year, season_name), TTEST, strip_zeros(season), "",
                    {crop_cd: estimate_signature(state, year, season, season_name, crop_cd)}, workbook, sheets)


def mark_confidential(state, year, season, season_name, crop_cd, workbook: Path, sheet: str) -> None:
    done_log.record(_log(state, year, season_name), CONF, strip_zeros(season), "",
                    {crop_cd: ttest_signature(state, year, season, season_name, crop_cd)}, workbook, [sheet])
