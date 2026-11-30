"""Make the annexure books of one report (8. Annexures, components/c08_annexures_final.py) into tools/_out/annexures/,
without the app and without touching 02_artifacts. Then look at them with excel_pages.ps1, or check the numbers with
check_annexures.py.

    python tools/make_annexures.py "TAMIL NADU" 2025-26 Kharif [Bi,Hi,Eng]
    -> tools/_out/annexures/<STATE>_<YEAR>_<report>/1Annexures(Bi).xlsx …
"""
import sys
import time

import pandas as pd

import _app

APP = _app.setup()
from src.components import c08_annexures as A  # noqa: E402
from src.components import c08_annexures_final as FN  # noqa: E402
from src.utils import folders as F  # noqa: E402

state, year, report = sys.argv[1].upper(), sys.argv[2], sys.argv[3].title()
langs = sys.argv[4].split(",") if len(sys.argv) > 4 else ["Bi"]
ml = pd.read_csv(APP / "00_database" / F.MASTER_LIST / state / year / "master_list.csv", dtype=str,
                 keep_default_na=False, encoding="utf-8-sig")
reports = A.report_seasons(ml)
if report not in reports:
    sys.exit(f"{state} {year} has no {report} report (it has: {', '.join(reports)})")
rep = A.build(state, year, ml, [x[0] for x in reports[report]])
print(state, year, report, "seasons", rep.seasons, "| previous year:",
      "none" if rep.py is None else f"{rep.py.year} ({len(rep.py.rows)} rows, from {rep.py.source})")
t = time.time()
made = FN.export(rep, _app.out("annexures", f"{state}_{year}_{report}"), langs)
print(f"{time.time() - t:.1f} s")
for p in made:
    print("  ", p)
