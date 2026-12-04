"""The report-workbook model of 7.2 / 7.3 (README Module 7, §8 F35): the reference workbooks' formulas
(resources/status_report_model.json.gz, tools/make_status_report_model.py) + the native helper sheets
(status_sheets.py) + the two input books built from the app's data (SD_CY / SD_PY, inputs.py), evaluated by
core/xlcalc.py."""
from __future__ import annotations

import gzip
import json
from functools import lru_cache

from krishi_soft.core import paths
from krishi_soft.core.xlcalc import Book, Engine, FormulaSheet, Sheet
from krishi_soft.modules.m07_status_report.status_sheets import _cells, native_sheet

INPUT_BOOKS = ("SD_CY", "SD_PY")


@lru_cache(maxsize=1)
def load_model() -> dict:
    with gzip.open(paths.status_model_file(), "rt", encoding="utf-8") as fh:
        return json.load(fh)


def engine(inputs: dict[str, dict[str, Sheet]]) -> Engine:
    """A fresh engine: model books + the input books {'SD_CY': {sheet: Sheet}, 'SD_PY': {...}}."""
    model = load_model()
    books = {}
    for alias, spec in model["books"].items():
        if alias in INPUT_BOOKS:
            books[alias] = Book(alias, inputs.get(alias, {}))
            continue
        sheets: dict[str, Sheet] = {name: FormulaSheet(alias, name, _cells(raw)) for name, raw in spec["sheets"].items()}
        for name, raw in spec.get("native", {}).items():
            sheets[name] = native_sheet(alias, name, raw)
        books[alias] = Book(alias, sheets, spec["links"])
    return Engine(books)


def outputs(kind: str) -> list[tuple[str, str, str]]:
    """[(book, model sheet, saved title)] of Tables.xlsx ('tables') or Annexures.xlsx ('annexures'), in order."""
    return [tuple(x) for x in load_model()[f"{kind}_out"]]


def sheet_cells(alias: str, sheet: str) -> list[tuple[int, int]]:
    """Coordinates of the formula cells of an output sheet (the cells the app fills)."""
    raw = load_model()["books"][alias]["sheets"][sheet]
    return sorted(k for k, v in _cells(raw).items() if isinstance(v, str) and v.startswith("="))
