"""Check the numbers of a 1Annexures(Bi).xlsx made by make_annexures.py against the engine's Annex XIX … XXIV tables
(components/c08_annexures.py annex19 … annex24, which were checked against the old RC-7 TAnnex).

Per sheet the numbers below the headings are compared as a multiset (serial numbers, page labels and column numbers
left out). "Only in book" is expected for the totals the engine's tables don't have: XXI (16 numbers per block with
data) and XXIV (36 per season and year with data). "Only in engine" must be 0.

    python tools/make_annexures.py "TAMIL NADU" 2025-26 Kharif
    python tools/check_annexures.py "TAMIL NADU" 2025-26 Kharif
"""
import re
import sys
from collections import Counter

import pandas as pd
from openpyxl import load_workbook

import _app

APP = _app.setup()
from src.components import c08_annexures as A  # noqa: E402
from src.utils import folders as F  # noqa: E402

NUM = re.compile(r"-?\d+(?:\.\d+)?")
state, year, report = sys.argv[1].upper(), sys.argv[2], sys.argv[3].title()
ml = pd.read_csv(APP / "00_database" / F.MASTER_LIST / state / year / "master_list.csv", dtype=str,
                 keep_default_na=False, encoding="utf-8-sig")
rep = A.build(state, year, ml, [x[0] for x in A.report_seasons(ml)[report]])
book = load_workbook(_app.OUT / "annexures" / f"{state}_{year}_{report}" / "1Annexures(Bi).xlsx")
DATA_COL = {"Annex-XIX": 3, "Annex-XX": 2, "Annex-XXI": 3, "Annex-XXII": 3, "Annex-XXIII": 2, "Annex-XXIV": 3}
ENGINE = {"Annex-XIX": A.annex19, "Annex-XX": A.annex20, "Annex-XXI": A.annex21, "Annex-XXII": A.annex22,
          "Annex-XXIII": A.annex23, "Annex-XXIV": A.annex24}
LABELS = {"Sl.", "Item", "Season / crop / agency", "Season / crop", "No.", "Particulars", "Season / agency",
          "Crop / agency", "_kind"}
bad = 0
for name, fn in ENGINE.items():
    got = Counter()
    for row in book[name].iter_rows(min_col=DATA_COL[name]):
        for c in row:
            if isinstance(c.value, str) and not re.search(r"[A-Za-zऀ-ॿ]", c.value) \
                    and not re.fullmatch(r"\s*\(\d+\)\s*", c.value):
                got.update(float(x) for x in NUM.findall(c.value))
    df = fn(rep)
    want = Counter()
    for col in df.columns:
        if col not in LABELS:
            for v in df[col]:
                if isinstance(v, str) or v != "":
                    want.update(float(x) for x in NUM.findall(str(v)))
    only_book, only_engine = got - want, want - got
    bad += sum(only_engine.values())
    print(f"{name:<12} book {sum(got.values()):>5} numbers, engine {sum(want.values()):>5};"
          f" only in book {sum(only_book.values()):>3}, only in engine {sum(only_engine.values())}")
    if only_engine:
        print("   only in engine:", dict(list(only_engine.items())[:12]))
print("OK – every engine number is in the book" if not bad else f"{bad} engine numbers missing from the book")
