"""The RC7 cleaning steps of test-data/11_RC7_Cleaning_Script/01_RC_Cleaning_Script.py (README Module 7.1), ported
rule for rule. The script's globals (state_cd, season_cd, st_cd, year) are parameters here.

Deviations, kept to what the app's data needs (README §8 F34):
- the identifier columns in TEXT_COLUMNS (EXPTID) stay text: pd.to_numeric would drop a state code's leading zero;
- a column the rules read but the file lacks is added blank first (the script would stop with a KeyError).
Everything else, including the order of the assignments (each rule sees the columns already changed above it), is
the script's.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TEXT_COLUMNS = ["EXPTID"]
CROP_MERGE = {55: 12, 57: 56, 52: 14}            # cotton B -> cotton A (Kharif, Rabi), sugarcane ratoon -> sugarcane

LOST_COLS = ['CCE', 'CFC', 'RCSSN', 'E1', 'E2', 'E9', 'E10', 'E11', 'E12',
             'ADH', 'QTYG', 'QTYP', 'E13', 'EQST', 'EQSB', 'EQSW', 'EQSP',
             'E14', 'STYPE', 'E3', 'SVARC', 'SEEDR', 'E4', 'IRR', 'E5',
             'IRRP', 'NIRR', 'FERTC', 'E6', 'QTN', 'CODN', 'QTP', 'CODP',
             'QTK', 'CODK', 'MANUR', 'E7', 'PEST', 'E8', 'E15', 'CROPER',
             'CROPCON', 'AFFECT']
READ_COLS = ['STAT', 'SESON', 'ST', 'YR', 'CROP', 'REJ', 'STAGIN', 'RSV', 'REXML', 'CFC', 'RCSSN', 'EQST', 'EQSB',
             'EQSW', 'EQSP', 'QTYG', 'QTYP', 'CROPCON', 'E13', 'E14', 'AFFECT', 'NIRR', 'QTN', 'QTP', 'QTK', 'CODN',
             'CODP', 'CODK']
REQUIRED = list(dict.fromkeys(READ_COLS + LOST_COLS))


def _numeric(rc7: pd.DataFrame) -> pd.DataFrame:
    out = rc7.copy()
    for c in out.columns:
        if c not in TEXT_COLUMNS:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def clean_rc7(rc7: pd.DataFrame, state_cd: int, season_cd: int, st_cd: int, year: int) -> pd.DataFrame:
    """The script's clean_rc7(): rows of one state, season and sample (ST), cleaned."""
    rc7 = rc7.copy()
    for col in REQUIRED:
        if col not in rc7.columns:
            rc7[col] = ""

    rc7 = (_numeric(rc7.drop_duplicates())
        .query("STAT == @state_cd and SESON == @season_cd and ST == @st_cd")
        .assign(
            YR=year
            , CROP=lambda x: x['CROP'].replace(CROP_MERGE)                       # adjusting cotton & sugarcane crop code
            , REJ=lambda x: (
                x['REJ']
                .where(x['STAGIN'].isin([1, 2, 3]), 0)
                .where(x['REJ'].isin([0]), 0)
            )
            , RSV=lambda x: x['RSV'].where(x["RSV"].isin([0, 1, 2, 3, 9]), 0)
            , REXML=lambda x: x["REXML"].where(
                ~(x["STAGIN"].isin([2, 3]) & ~x["REXML"].isin([1, 2, 3, 4, 9])),
                9
            )
            , CFC=lambda x: x["CFC"].where(
                ~(x["STAGIN"].isin([1, 2]) & ~x["CFC"].isin([1, 2, 3, 4])),
                4
            )
            , RCSSN=lambda x: x["RCSSN"].where(
                ~(x["STAGIN"].isin([1, 2]) & ~x["RCSSN"].isin([0, 1, 2, 3, 9])),
                0
            )
            , EQST=lambda x: x["EQST"].where(~(x["STAGIN"].isin([1, 2]) & x["EQST"].isna()), 9)
            , EQSB=lambda x: x["EQSB"].where(~(x["STAGIN"].isin([1, 2]) & x["EQSB"].isna()), 9)
            , EQSW=lambda x: x["EQSW"].where(~(x["STAGIN"].isin([1, 2]) & x["EQSW"].isna()), 9)
            , EQSP=lambda x: x["EQSP"].where(~(x["STAGIN"].isin([1, 2]) & x["EQSP"].isna()), 9)
            , QTYG=lambda x: (
                x["QTYG"]
                .where(x["STAGIN"] != 2, None)
                .where(~(x["STAGIN"].eq(1) & x["CROPCON"].eq(4)), 0)
            )
            , QTYP=lambda x: (
                x["QTYP"]
                .where(x["STAGIN"] != 2, None)
                .where(~(x["STAGIN"].eq(1) & x["CROPCON"].eq(4)), 0)
            )
            , E13=lambda x: np.where((x['REJ'] == 1) | np.isin(x["STAGIN"], [2, 3]), None, x["E13"])
            , E14=lambda x: np.where((x['REJ'] == 1) | (x['STAGIN'] == 3), None,
                                     np.where(np.isin(x['CROP'], [14, 33, 44]), 8, x['E14']))
            , AFFECT=lambda x: x['AFFECT'].where(~((x['STAGIN'].isin([1, 2])) & (x['CROPCON'].isin([1, 2]))), 0)
            , NIRR=lambda x: np.where(x['NIRR'].isna(), 0, x['NIRR'])
            , IRR=lambda x: np.where(x['NIRR'] > 0, 1, 0)
            , CODN=lambda x: np.where(x['QTN'] > 0, 1, x['CODN'])
            , CODP=lambda x: np.where(x['QTP'] > 0, 2, x['CODP'])
            , CODK=lambda x: np.where(x['QTK'] > 0, 3, x['CODK'])
            , QTN=lambda x: np.where(x['CODN'] == 9, 0, np.where(x['CODN'] == 8, None, x['QTN']))
            , QTP=lambda x: np.where(x['CODP'] == 9, 0, np.where(x['CODP'] == 8, None, x['QTP']))
            , QTK=lambda x: np.where(x['CODK'] == 9, 0, np.where(x['CODK'] == 8, None, x['QTK']))
            , FERTC=lambda x: np.where(((x['QTN'] > 0) | (x['QTP'] > 0) | (x['QTK'] > 0) | (x['CODN'] == 9)
                                        | (x['CODP'] == 9) | (x['CODK'] == 9)), 1, 0)
        )
    )

    for col in LOST_COLS:
        if rc7[col].dtype.kind in "iub":            # pandas 2 upcast these silently; pandas 3 refuses NaN in int
            rc7[col] = rc7[col].astype("float64")
        rc7.loc[rc7['STAGIN'] == 3, col] = np.nan

    return rc7
