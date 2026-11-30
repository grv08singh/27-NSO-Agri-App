# CLAUDE.md

The app is in `03_Agri_App/` — a PySide6 Windows app for NSO (FOD) AS 2.0 crop cutting experiments, for every state.
The rest of the repository is reference material (old Access tools, office workbooks, an older estimate engine).

**Before changing anything, read `03_Agri_App/README.md` (what each module does, where its files go) and
`03_Agri_App/DEVELOPER_GUIDE.md` (how the code fits together, the rules and why, decisions taken with the office, what
has been checked, open items).** Checks and helpers are in `03_Agri_App/tools/` (see its README).

## Hard rules
- **State-wise and year-wise, always**: every file the app writes or keeps — raw copies, database, outputs, backups,
  logs — goes under `<top folder>/<NN_module>/<STATE>/<YEAR>/`. Nothing may hold several states or years together.
- **All states**: never hard-code one state's codes, crops, seasons or districts; take them from the state's master
  list or a per-state lookup.
- **CSV** for stored data and app reports; Excel only for the office deliverables listed in the guide.
- **Copy the old tool, then check against it**: a module that replaces an old Access / Excel tool reproduces it exactly;
  check the numbers with the tools in `03_Agri_App/tools/` and write down every difference and why.
- **Old files are read-only**: open old .mdb / .accdb / .xlsx only as copies (`tools/_app.copy_of`).
- **Never edit imported schedules**: changes are lines in `00_database/04_datavalidation/<S>/<Y>/corrections.csv`,
  applied by `04_src/utils/schedules.py`; automatic fixes are proposed and the user confirms them.
- **Minimal UI**: no dashboards, charts, extra tabs, explanatory notes or status lines unless asked; typed code boxes
  with hints for known items, dropdowns with counts for discovering; check pages at 900 × 600, scaling 125 %.
- **Keep it fast**: refresh only the page on screen; no `resizeColumnsToContents` on big tables (`look.fit_columns`);
  time changes on the real data folder (`tools/timing.py`).
- YR = the first year (2025-26 → 2025); schedules are keyed by Exp-ID + YR.
- No author / credit lines in any output.
- Test anything that writes on a COPY of `03_Agri_App`, never on the real data folders.

## Running
- `03_Agri_App/04_src` is imported as `src` via `03_Agri_App/bootstrap.py` — call `bootstrap.setup()` first
  (`python -m src.…` does not work).
- Window: `python 03_Agri_App/app.py` or `03_Agri_App/run_app.bat`. One module without the window:
  `python 03_Agri_App/run_step.py <0|1|2|5|6|7|8> [STATE YEAR] …`.
- New library → add it, pinned, to `03_Agri_App/runtime_requirements.txt` (used by `setup_runtime.ps1` on other PCs).
- When the import reading code changes, raise `CACHE_VERSION` in `04_src/components/c01_importschedules.py`.
