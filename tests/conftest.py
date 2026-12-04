"""Every test runs against its own temporary folders (a config.toml written into tmp_path)."""
from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd
import pytest

from krishi_soft import config
from krishi_soft.core import repo

REPO_ROOT = Path(__file__).resolve().parents[1]

CROP_INFO = """STATE,SEASON,CROPCODE,CROPNAME,CROP_CD,CROP_NM,MAX_WEIGHT
33,1,1400,SUGARCANE,14,SUGARCANE,500000
33,1,0311,JOWAR_UI,03,JOWAR,
33,1,1211,MAIZE_UI,12,MAIZE,
33,1,1211,COTTON_A_UI,12,COTTON_A,
"""


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    text = (REPO_ROOT / "config.toml").read_text(encoding="utf-8")
    (tmp_path / "config.toml").write_text(text, encoding="utf-8")
    common = tmp_path / "artifacts" / "a00_common_db"
    common.mkdir(parents=True)
    (common / "crop_info.csv").write_text(CROP_INFO, encoding="utf-8")
    (tmp_path / "resources").mkdir()
    shutil.copy(REPO_ROOT / "resources" / "as20.docx", tmp_path / "resources" / "as20.docx")
    for f in (REPO_ROOT / "resources").glob("status_*"):              # Module 7.2 / 7.3 model + templates
        shutil.copy(f, tmp_path / "resources" / f.name)
    (tmp_path / "Import_MasterList").mkdir()
    (tmp_path / "Import_Schedules").mkdir()
    config.use(tmp_path / "config.toml")
    repo._cache.clear()
    yield tmp_path
    config.use(config.DEFAULT_CONFIG)
    repo._cache.clear()


def ml_row(**kw) -> dict:
    """A Tamil Nadu Master List row (strings, as in the files)."""
    row = {"YEAR": "2025-26", "SEASONCODE": "1", "SEASONNAME": "KHARIF", "SAMPLE": "1", "SAMPLENAME": "CENTRAL",
           "STATE": "33", "STATENAME": "Tamil Nadu", "SHORTSTATE": "TN", "ROCODE": "332", "RONAME": "CHENNAI",
           "DISTRICT": "01", "DISTRICTNAME": "THIRUVALLUR", "SELORDER": "01", "EXPT": "1", "CROPCODE": "1400",
           "CROPNAME": "SUGARCANE", "EXPTID": "133010114001"}
    row.update(kw)
    return row


def rc7_row(**kw) -> dict:
    row = {"EXPTID": "133010114001", "SRL": "1", "RC": "7", "ST": "1", "YR": "2025", "SESON": "1", "CROP": "14",
           "STAT": "33", "DIST": "01", "VILL": "01", "EXPNO": "1", "STAGIN": "1", "QTYG": "360", "QTYP": "360000",
           "REJ": "0", "CROPCON": "1", "AFFECT": "0", "CROPER": "100"}
    row.update(kw)
    return row


def write_excel(path: Path, sheets: dict[str, list[dict]]) -> Path:
    with pd.ExcelWriter(path) as xw:
        for name, rows in sheets.items():
            pd.DataFrame(rows).to_excel(xw, sheet_name=name, index=False)
    return path
