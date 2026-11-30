# Developer guide — Agri App (AS 2.0 crop cutting experiments)

For anyone developing this app further. `README.md` says **what** each module does and where its files go; this guide
says **how the code fits together, the rules and why they exist, the decisions already taken with the office, what has
been checked, and what is still open** — module by module. Read both before changing anything.

---

## 1. What the app is

A Windows desktop app (PySide6) for NSO (FOD) work on **AS 2.0 crop cutting experiments (CCE)**: from the yearly master
list of planned experiments, through importing the filled schedules, checking and correcting them, to the yield
estimates and the report tables / annexures the office sends out.

* It is for **every state**. Bihar, Tamil Nadu and Gujarat are only the test data on hand.
* It replaces an older workflow of **Access databases and Excel workbooks** (the "old tools"). Most modules are
  deliberate copies of one old tool, and were checked against it. The old tools are in the repository
  (`../01_estimate_files/`, see §9) — they are the reference whenever the logic is in doubt.
* The data source is changing: the AS 2.0 software / ESCH `.mdb` files are being closed, and **DGCES** (the state
  governments' digital CCE app, Excel exports) is the future source. Both are imported today (see module 1).

## 2. Running it

* **Python**: 3.13 with the libraries of `requirements.txt` / `runtime_requirements.txt` (pinned versions).
  On the dev PC Anaconda's Python was used (`%USERPROFILE%\anaconda3\python.exe`); it also has pyodbc + the Access driver.
* **Window**: `python app.py`, or double-click `run_app.bat` (picks `runtime\` → `.venv\` → Anaconda/Miniconda; if none
  can run the app it sets up `runtime\` once with `setup_runtime.ps1` — embeddable python.org Python + pinned
  libraries, ~800 MB, needs internet once, no admin rights). `set AGRI_DRYRUN=1` first to only see which Python it picks.
* **Without the window**: `python run_step.py <module> [STATE YEAR] [options]` (see the docstring of `run_step.py`).
* **`04_src` is imported as `src`**: a Python package name cannot start with a digit, so `bootstrap.py` maps `src` →
  `04_src` and changes to the `03_Agri_App` folder (all paths in `config.yaml` are relative to it). Every entry point
  (`app.py`, `run_step.py`, test scripts) must call `bootstrap.setup()` first. `python -m src.…` does not work.
* `.mdb / .accdb` import needs the **Microsoft Access Database Engine (x64)** on the PC; everything else works without it.
* **View Schedule → PDF** needs Microsoft Word (it fills `resources/as20.docx` and saves it as PDF).

## 3. How the code is laid out

```
03_Agri_App/
  04_src/
    components/c0N_<module>.py      the work (pure pandas / openpyxl; no Qt) – one or more files per module
    pipelines/p0N_<module>_pipeline.py   run a module without the window (used by run_step.py)
    app/window.py                   main window, StepTab base class, Import Schedules page, work page, data view
    app/page_<module>.py            one page per module (Qt)
    app/look.py                     the look (KrishiStat style), widgets, fit_columns, FlowLayout, fit_to_screen
    app/states_page.py, ml_import.py   States page (cards) and the master-list import dialog
    utils/folders.py                module folder names – the same under every top folder
    utils/schedules.py              THE way every module reads imported schedules (corrections applied)
    utils/masterlist_checks.py, masterlist_compare.py, raw_inbox.py, schedule20.py, common.py
    resources/                      templates and lookup tables (see each module)
    logger/                         logging to 03_logs/<STATE>/<YEAR>/<date>.log
  00_database/ 01_raw_data/ 02_artifacts/ 03_logs/ 05_backup/   data (see §4.1)
```

**Data flow**

```
master list (00) ──► planned experiments per state + year (00_database/00_masterlist/<S>/<Y>/master_list.csv)
schedules (1)    ──► RC-7 + Schedule 2.0 block tables per state + year (02_artifacts/01_importschedules/<S>/<Y>/)
                        │
            utils/schedules.py  ◄── corrections.csv (00_database/04_datavalidation/<S>/<Y>/) written by 4 and 7
                        │          applied on every read, so the import itself is never edited
     ┌──────────┬───────┴─────┬───────────┬─────────────┬──────────┐
  2 Control  3 View      4 Data       5 Estimates ► 6 Estimate   7 RC7 ► 8 Annexures
  Register   Schedule    Validation   (area sheets)   Report     (final)   (RC-7 tables + annexures)
```

**Adding or changing a module page**

* A page is a subclass of `StepTab` (`app/window.py`): set `number`, `title`, `tab`; build widgets in `__init__`;
  put the data work in `refresh()` (called when the page is shown and after imports / saves). Long jobs go through
  `self.run(fn)` (a `Worker` thread; log lines appear in the page's log).
* Register it in `MainWindow.__init__` (`self.steps`, `modules`). Folder name in `utils/folders.py`, pipeline in
  `pipelines/`, a branch in `run_step.py`.
* `uses_season_crop = False` hides the work page's Season / Crop lists for pages that pick their own scope (7, 8).
* `self.scope` = the open state, year, season, crop (`Scope` in window.py; `scope.yr` = RC-7 YR = first year).
* **Speed matters** (the user noticed every slowdown): only the page on screen is refreshed (`refresh_modules`);
  a page is shown first and refreshed on `QTimer.singleShot(0, …)` with a wait cursor; never call
  `resizeColumnsToContents` on big tables — use `look.fit_columns(view)` (sizes on 150 rows); debounce search boxes
  (250 ms); cache expensive reads per data "stamp" (see `schedules.stamp`). Time changes against the **real** data
  folder (it has thousands of corrections), not a small copy.

## 4. Ground rules (each one was asked for, most of them more than once)

### 4.1 Everything state-wise and year-wise — hard rule
Every file the app writes or keeps — raw copies, database, artifacts, reports, backups, logs — goes under
`<top folder>/<NN_module>/<STATE>/<YEAR>/…`. **No file or folder may hold several states or years** (no all-states CSV,
no shared cache). Top folders: `00_database` (stored data, hidden), `01_raw_data` (copies of picked input files),
`02_artifacts` (outputs), `03_logs`, `05_backup` (old copy before anything stored is replaced). Module folders:
`00_masterlist, 01_importschedules, 02_controlregister, 03_viewschedule, 04_datavalidation, 05_estimates,
06_estimatereport, 07_rc7, 08_annexures`. After a change, list the top folders and check nothing is outside a
STATE/YEAR folder. *Why*: the office handles many states; their data must never mix.

### 4.2 All states, no hard-coding
Never hard-code Bihar (or any state's) codes, crops, seasons, districts. What differs by state comes from that state's
master list or a per-state lookup. Blocks the test files don't use still matter for other states: 3.1 tree crops
(Kerala), 5.2 pickings (cotton), 5.3 coconut / arecanut, Block 10 L1/L2 (potato, state 21).

### 4.3 CSV for app data; Excel only for office deliverables
Stored data and app reports are CSV (UTF-8 with BOM, opens in Excel; no row limit; fast). A multi-sheet report is a
folder of CSVs. **Exceptions the user asked for**: NR files (office Excel format), 5. Estimates workbook, 6. Estimate
Report workbook, 8. Annexures / Y-table workbooks.

### 4.4 Copy the old tool, then check against it
When a module replaces an old Access / Excel tool, reproduce its logic **exactly** (including quirks), check the
numbers against the old outputs, and list every difference with its reason. Where the old tool had a real mistake,
the app does it right and the difference is written down (README + this guide). Old files are **read-only**: copy them
to a temp folder before opening (Access changes files on open).

### 4.5 Corrections are never silent, never in the import
The imported schedules are never edited. Every change (4. Data Validation edits, 7. RC7 fixes) is a line in
`corrections.csv` and applied when schedules are read (`utils/schedules.py`). Automatic fixes are **proposed**; the user
ticks / confirms; then they are saved. Re-importing the same file never undoes a correction; a REVISED file that brings a
new value for that field wins.

### 4.6 Minimal UI
* Pages are plain: title, a few buttons, a few counts, the table that matters. The user removed dashboards, charts,
  extra tabs, explanatory notes and status lines more than once — don't add them back unless asked.
* Known item → **typed code box with a hint** ("4 digits", "1 or 2"). Discovering what exists → **dropdown with counts**
  listing only values that exist.
* Check every page at the app's minimum size (900 × 600, Windows scaling 125 %) — nothing cut off or overlapping.
* Ask before anything destructive; confirmations list old → new values and default to *No*.

### 4.7 Other conventions
* **YR = the first year** of the agricultural year (2025-26 → 2025), as RC-7 stores it. (Gaurav's original pipeline
  used the second year for the master list, which made the join fail.)
* Schedules are keyed by **Exp-ID + YR** — the Exp-ID has no year in it (1,369 Exp-IDs repeat between NSSAS2024 and 2025).
* Never put author / credit lines in outputs (they were removed from the old templates on request).
* Write in plain words in the UI (e.g. "Poor crop – No cause", not "CHECK 1"); tooltips explain codes.

## 5. Codes you will meet

| Item | Meaning |
|---|---|
| Exp-ID (12 digits) | sample (1 Central / 2 State) · state (2) · district (2) · order of selection of village (2) · crop code (4) · expt no. (1) |
| Sample / ST | 1 Central, 2 State; "Pooled" / "Combined" = both (or several crops pooled in 5) |
| Season | codes from the master list; usually 1 Kharif, 2 Bhadai, 3 Agahani/Aghani, 4 Rabi, 5 Summer. **Kharif report = 1–3, Rabi report = the rest** |
| Crop code | 4 digits (crop + variety / irrigation); **CROP2** = first two digits = the crop group used by RC-7 tables and annexures |
| STAGIN | 1 harvested (checked at harvest), 2 missed (post-harvest check), 3 lost |
| REJ | 1 = rejected for analysis |
| CROPCON / CROPCOND | 1 good, 2 normal, 3 below normal, 4 destroyed |
| AFFECT / AFF | 0 none, 1 heavy rain, 2 flood, 3 drought, 4 pests, 9 others |
| QTYP | yield in grams per plot (the estimate's yield); QTYG = kg; WEIGHT (Block 9) = plot weight in kg |
| CONFAC | ⌊CCF × 10,000⌋, conversion factor; yield kg/ha = CONFAC × QTYP ÷ 10,000 |
| E1 … E16 | error / departure codes of RC-7 (selection, measurement, weighment, ancillary items …) |
| RC-7 layout | official 59-field `rc7.dbf` layout (Sch. AS 2.0 Table-2, record type 7), in order: RC, ST, YR, SESON, CROP, NEXP, NEXNR, CONFAC, STAT, DIST, VILL, RSV, EXPNO, STAGIN, REXML, CCE, CFC, RCSSN, E1–E15, ADH (harvest date), QTYG (kg), QTYP (g/plot), EQST / EQSB / EQSW / EQSP (equipment: tape, balance, weights, pegs), STYPE, SVARC, SEEDR, IRR, IRRP, NIRR, FERTC, QTN / CODN, QTP / CODP, QTK / CODK, MANUR, PEST, REJ, CROPER, CROPCON, AFFECT |

## 6. Module by module

### 00. Master List — `c00_masterlist.py`, `utils/masterlist_checks.py`, `app/ml_import.py`, `states_page.py`
* **What**: the planned experiments of a state + year; imported once a year on the States page (not a module tab).
* **Rules**: KrishiSoft's checks in *lenient* mode — cosmetic problems are cleaned and listed; real errors (blank /
  wrong-width codes, one code with two names, same Exp-ID with different data, several states / years in a file) reject
  the file with an error-report folder. A rejected file never changes the stored list; a new file replaces only the
  seasons it contains; old list → `05_backup` (last 20). Review dialog shows season-by-season changes before storing.
* **Hindi names** for reports come from its columns HSTATENAME / HSEASONNAME / HCROPNAME.
* **Parked (agreed to wait)**: outputs should record which master list they used and say "out of date" after a
  replace; "restore previous list" button; validation must *flag* rows not in the master list, never delete them;
  season label in the comparison shows the old list's name.

### 1. Import Schedules — `c01_importschedules.py`, `c01_importschedules_dgces.py`, `c01_dgces_rc7/`, `utils/schedule20.py`
* **Common data model** (user: "mdb is a complete source"): every source becomes the **AS 2.0 Schedule 2.0 tables** —
  EXPTMASTER, the 16 block tables `Sch20Block1 … 12` (+3p1, 5p1–5p3, 8P1/8P2, 9P1/9P2) and `Sch20RC7` — exactly the
  .mdb columns, values as text, + YR, SOURCE, SOURCE_FILE. Every module reads only this model.
* `.mdb / .accdb / .zip` (ESCH field files and the whole-year NSSAS .mdb) → `mdb/`. Newer file wins per Exp-ID + YR.
* **DGCES Excel** (sheets `FinalNSOFieldData` supervisor + `FinalNSO_PW_FieldData` primary worker, joined on village
  LGD + crop + expt no.) → the same tables in `dgces/`. Mapping: `DGCES_to_Schedule2.0_block_mapping.xlsx` (not in
  this repository – it is in the `DGCES/` folder of the 26-NSO-Estimate-MDB-to-Py repo); RC-7 codes by the `c01_dgces_rc7` package (copied from KrishiStat's rc7 code).
  * **The user picks the sample** (Central / State) for DGCES files; without it they are skipped.
  * **EXPTID is blank for DGCES**: DGCES has LGD codes but no order of selection; .mdb has O/S but no LGD. Decision:
    *don't force a link* ("transition mode"). Each DGCES row has `DGCES_KEY` (year|season|state LGD|district LGD|village
    LGD|crop|expt) and `DGCES_ID.csv` keeps LGD codes + names. Future key = the DGCES one. Still needed: a per-state
    **LGD → AS 2.0 district table** and a **DGCES crop name → AS crop code table** (a name-matching test on Bihar matched
    only 14 of 86, so name matching is not viable). Codes still undecided are in `config.yaml → DGCES_codes`.
* Only the **open** state + year is imported; rows of other states / years in a file are left out (named in the log);
  a file with none of them is refused before copying.
* **Cache**: each file's result is kept in `00_database/01_importschedules/<S>/<Y>/file_cache/`; unchanged files are not
  re-read. **Raise `CACHE_VERSION` in `c01_importschedules.py` whenever the reading code changes.**
* Outputs are rebuilt from the raw files on each run — never appended (Gaurav's original appended on every run and
  doubled the rows).

### Shared: `utils/schedules.py`
`rc7(state, year)`, `blocks(state, year, exptid=None)`, `blocks_by_exptid`, `dgces_ids`, `corrections`, `stamp`.
Applies `corrections.csv` on every read; indexed by Exp-ID and cached per stamp (the first version scanned the whole
column per correction line — with ~7,000 lines it took 7 s per module and the app "hung"). If the store layout
changes, only this file should change.

### 2. Control Register — `c02_controlregister_summary.py`, `app/page_controlregister.py`
* Copy of the old AS 2.0 `control register.accdb` (via KrishiSoft_V0.1). Planned = master list; Received = has RC-7;
  Harvested = STAGIN 1 − REJ 1; Missed = STAGIN 2; Lost = STAGIN 3; Harvest % = harvested × 100 / planned. An Exp-ID in
  both DGCES and ESCH counts once (as ESCH). DGCES counted as "received (not linked yet)".
* Tabs By crop, By RO / SRO, NR (Not Received), Received-not-in-master-list.
* **NR export** = the office's own Excel format (`NR/<dd.mm.yyyy>/Central|State/NR_<CROP>_<SAMPLE>_<year>.xlsx`: one file
  per season + crop group + sample, varieties grouped, RAPE_MUSTARD → R&M, season prefix only if the crop group is in
  more than one season, Central has RONAME and State not, sorted RO then EXPTID, Calibri 11 bold header, thin borders).
  NR lists offer only values that still have NR, with counts (user asked for dropdowns after trying typed codes).
* Checked: Bihar 2025-26 planned 2030, received 1160, NR 870, harvested 1092, missed 62, lost 6; AGHANI PADDY STATE NR
  file identical to the office's.

### 3. View Schedule — `c03_viewschedule.py`, `app/page_viewschedule.py`, `resources/as20.docx`
* Fills the official Schedule 2.0 Word form (964 `#placeholders`; letter = block, column, row/SRL) and saves PDF via
  Word. Mapping verified identical to 59 old printouts (57,294 cells, 0 differences).
* UI decided by the user: **type the Exp-ID parts** (no data table, no dropdowns), Search → found / in master list but
  not imported / not in master list. Read-only (no editing: "makes it complicated"). Missing values print blank.
  A planned-but-not-received Exp-ID is **not** printable (no blank form). Print all asks above 50.
* Block 5p3 mapping is structural only; DGCES printing waits for the Exp-ID link.

### 4. Data Validation — `c04_datavalidation.py`, `app/page_datavalidation.py`, `resources/max_yield.csv`
* Copy of the old `YIELD CHECKING.accdb` (forms queryp / query / yield and the VBA `WEIGHT_AfterUpdate`) + a **minimum
  yield** the user added. Rows: experiments of season + sample + crop with Block 9 (SRL 1), RC-7, Block 5p1, Block 10.
* **Yield rule (old VBA)**: crops 3000 / 2400: QTYG = WEIGHT, QTYP = NETWEIGHT typed; crop 2000 in state 21 (potato):
  NETWEIGHT = QTYP = WEIGHT × 10 / (L1 + L2) × 1000; else QTYG = WEIGHT, NETWEIGHT = QTYP = WEIGHT × 1000.
  "Run yield conversion" applies it to all rows.
* Red: net weight ≥ maximum; < minimum (except condition 4); "Poor crop – No cause" (cond. 3/4, AFF 0); "Good crop –
  Affected" (cond. 1/2, AFF ≠ 0); REJ 1. Save asks (old → new list), writes corrections.csv, keeps a backup.
* Maximum yield from the old `yield rc7` table or saved per state + year (`yield_limits.csv`). Some crop codes have no
  maximum (e.g. Bihar 9112, new 2026-27 codes, Gujarat 5900): nothing is red until the office saves one — **don't
  invent limits from the data**.
* Exports Outliers (red rows) / Basic Data (all) as CSV per crop + sample.
* The older "Checker.exe" rules were dropped by the user (kept only as an idea: Exp-ID parts vs RC-7 consistency;
  min/max/good/normal yield per crop).

### 5. Estimates — `c05_estimates.py`, `c05_estimates_report.py`, `app/page_estimates.py`
* Copy of the old **ESTIMATE.accdb** (queries `estimate query final`, `central harvest`, Query1/4, COL11NIJ2, finalquery;
  reports INTERMEDIATE TABLE, variance, %se, BASIC DATA). Yield = Round(Σ Avy × Area / Σ Area); CCF = average of non-zero.
* Plots: harvested (STAGIN 1) with RC-7, corrections applied. **Rejected plots ARE used** (as the old `central
  harvest`) and shown red in Estimate BD. (The user switched this twice; this is the final decision.)
* Villages counted only for orders of selection 01–30 (the old o/s1…o/s30 flags).
* **Area sheet** per district: area, merge code, CF, driage, recovery. Merge semantics: row A with merge code C absorbs
  C's stats (village, Σy, Σy², n, area, cf, col11, nij2); C must be marked **1** (left out → CF / driage / recovery 0),
  otherwise it is counted twice. Office rule: a district with < 4 expts is merged into another — such rows are red.
  Saved in `00_database/05_estimates/<S>/<Y>/` (estimate_inputs.csv, area_sheets.csv).
* **Sample**: Central / State / Combined (one at a time). Combined = two rows "Crop code [typed] ☐ Central ☐ State"
  pooled (e.g. 1611 State + 1612 State = 1600; up to 4 parts in the old tool). Combined is not only Central + State.
* **Export**: one plain Excel workbook, sheets in the office printout order: Area Sheet → Intermediate Table → Variance
  (1–14) → (%) S.E. → Compiled Data → Estimate BD.
* **Checked**: Tamil Nadu 2024-25 / 2025-26 vs the office's stored estimates in `../01_estimate_files/ASSOFTWARE/
  ESTIMATE.accdb`: 47 of 61 identical district by district (the rest differ only in plot data — later receipts or
  weights the office changed inside the old form). Bihar MAIZE_HY Central 3,054 kg/ha, %SE 5.5; PADDY_HYI vs the office
  printout: yield 2971, var 5133, SE 71.64, %SE 2.4 — all equal.
* **Not covered**: Kerala per-tree crops (arecanut, banana, coconut, pepper, tapioca — Excel method with per-tree
  yields, bearing-area ratio, SE = √Σ(Ai·SEi)² / ΣAi) and Tamil Nadu cotton pickings (Block 5 part 2, groups A/B,
  ginning ratio, lint/ha). Their Excel workbooks are in `../01_estimate_files/`. Don't assume the Access formula fits
  every crop.
* `../01_estimate_files/ASSOFTWARE/ESTIMATE_Calculation_Workflow.md` is wrong in places (says rejected are excluded;
  its §11.2 variance formula is not what the reports compute) — trust the Access queries / reports.

### 6. Estimate Report — `c06_estimatereport.py`, `c06_estimatereport_excel.py`, `app/page_estimatereport.py`
* For an estimate saved in 5 (same picker, `SamplePicker` mixin in page_estimates.py): **Information Accompanying**
  (current vs previous year), **T-test** (|Y1 − Y2| / √(V1 + V2) vs 1.96: current vs previous year, current vs CES), and
  the **Confidential Sheet** in Hindi (the office letter; agencies केन्द्रीय / राज्य / सम्मिलित).
* Previous-year figures are filled from the app when that year is in it (tinted); typed values win
  (`report_inputs.csv`).
* The old `CURRENTINFORMATIONACCOMP` had slips (NR subtracted rejected again, yield classes subtracted twice,
  "affected" counted CROPCOND) — corrected in the app.

### 7. RC7 — `c07_rc7.py`, `app/page_rc7.py`, `resources/rc7_code_rules.csv`, `resources/seed_ratio.csv`
* **RC-7 (crop cutting record) only** — RC-1/2/3 area enumeration is out of scope (user).
* Sources: `RC7 2025-26.accdb` (module Vald20 / DataValidation20, ValdRules20 = 40 code rules, tblMaxYield SeedRatio)
  and `../06_RC_Cleaning.zip` (`clean_rc7` rules). The old YR rule ("2020, 2021") was stale → YR = first year.
* **Proposed corrections** grouped by field / now → proposed / why / crop / sample, all ticked → "Apply ticked…" asks →
  corrections.csv. **Problems** list for what can't be fixed automatically (typed "New value", saved the same way).
  Yields are **not** edited here — they are fixed in 4 (plot weight drives QTYG and QTYP).
* Deliberately safer than the cleaning script: IRR / FERTC only ever set to 1 (never zeroed; doubtful cases → Problems);
  Tamil Nadu-specific crop recodes (55→12, 57→56, 52→14) **not** applied; CONFAC only from 5's saved area sheets.
  Cleaning-script weak spots: crop details hard-coded Kharif Central; RC7 YR = year vs RC1–3 year + 1; median / mean fills.
* **Mark final / Unmark final** per crop + sample: stores `final.csv` (with a sha1 fingerprint of the RC-7 fields) +
  `final_rows.csv`, writes `02_artifacts/07_rc7/<S>/<Y>/final/RC7_final.csv` for 8. Final crops are locked; if the data
  changes later (re-import, Data Validation) the page warns and offers "Mark final again".
* Scope: all crops; season tick boxes (one per master-list season) + Central / State; Season / Crop lists hidden.
* Real data: Bihar 2025-26 → 5,222 fixes in 168 groups, 125 problems.

### 8. Annexures — `c08_annexures.py` (engine), `c08_annexures_tables.py`, `c08_annexures_final.py`, `c08_annexures_excel.py`, `app/page_annexures.py`
* The RC-7 tables and annexures of the office report. **Two reports a year**: Kharif (season codes 1–3, e.g. Bihar
  Bhadai + Agahani) and Rabi (the rest, e.g. Rabi + Summer); one or two seasons each; this year (CY) vs previous year (PY).
* **This year**: the app's corrected RC-7 (rows marked final in 7 for final crops, current rows for the others);
  planned from the master list. **Previous year**: the app's own data first; only if missing, a file loaded by the user
  (old State Details Excel sheet RC-7, rc7.dbf, CSV, .mdb) → `previous_rc7.csv`.
* **CONFAC table** on the page: per season + crop + sample, source RC-7 / 5. Estimates / typed; missing ones red, typed
  values → `confac.csv`.
* **Y-tables** (`1Tables S-1.xlsx`, `S-2 …`, `1Tables 8,9,10-Y.xlsx`) = **exact copies of the old workbooks**: the old
  print sheets are templates (`resources/annex_tables_S.xlsx`, `annex_tables_8910.xlsx`, labels in
  `annex_tables_cells.json`); the old calculation sheets are rebuilt in memory and every formula is evaluated by a small
  **Excel formula evaluator** (`Book` / `V` in `c08_annexures_tables.py`: Excel semantics for blank vs "" vs 0, `&`,
  IF / SUM / ROUND / FIXED / …). Checked: 8,662 cells equal to the old Bihar K24 files except the old Excel's own slips
  (Y-7 second crop's %SE uses the first crop's yields; Y-10 post-harvest "% with fertilizer" tests the wrong column;
  Y-13 State half takes pesticide counts from post-harvest plots; "YEAR:2" in S-2 titles).
* **Annexure books** `1Annexures(Bi / Hi / Eng).xlsx`, Annex **XIX – XXIV only** (XVI, XVII, XVIII, XXV are typed by the
  office). Built by `c08_annexures_final.py` from the office's **professional final Bilingual book**
  (`resources/annex_final_Bi.xlsx`, Gujarat Kharif 2024-25, made by hand; original also at `../1Annexures(Bi) - p.xlsx`):
  each sheet is written by copying its rows (heading, season row, crop / agency blocks, totals, closing double line) with
  styles, heights, merges and the cells' own padding (`'750  '`, `'( 95.5) '`, `'6(  2.5)'`); headings = the template's
  shown text with state / years / season swapped in (its hidden `Common` sheet is not kept). XX / XXIV pages hold what
  page 1 of the template holds (by row height), then a "Contd.." heading; pages labelled अ-18/A-18 onwards. Two seasons
  are added in the same style (XIX second column set, XX / XXIV season rows + XXIV per-season totals, XXI / XXIII blocks,
  XXII a page per season). Hindi / English books = the Bilingual one with each cell keeping one language.
  Crop names = words shared by all crops of the CROP2 group, irrigation words dropped (ज्वार/JOWAR; PADDY KAR and
  PADDY SAMBA stay apart).
* Number rules copied from the old books: Excel rounding (`xround`, halves up — Python's `round` differs);
  percentages that must add to 100 are fixed on the largest (`fix100`); XXIII "not using" % = sum of separately rounded
  percentages; a rejected plot is also counted in its stage, so "not received" can go below 0 (old behaviour).
* Checked: the engine's Annex XIX–XXIV equal the old RC-7 TAnnex (rebuilt from its formulas) for Bihar K24; the books'
  numbers equal the engine for Tamil Nadu and Bihar, Kharif and Rabi. (The old `1Annexures(Hi/Bi)` files hold stale
  2022-23 cached values — don't compare against them.)

## 7. How things were tested

The scripts for this are in **`tools/`** (see `tools/README.md`): `check_estimates.py` (5 vs the old ESTIMATE.accdb),
`check_ytables_vs_old.py` (8's Y-tables vs the old Excel set), `make_annexures.py` + `check_annexures.py` (8's books vs
the engine), `timing.py`, `screenshots.py`, and the readers for old Access / Excel files and printed pages.

* **Never test on the real data folder when writing**: copy `03_Agri_App` (or the state's data) to a temp folder and
  point a script at it; time performance on the real folder (read-only).
* Qt pages can be driven headless: `QT_QPA_PLATFORM=offscreen`, create `MainWindow`, click buttons, read widgets.
* Excel outputs were checked by printing every sheet to PDF with Excel (COM `ExportAsFixedFormat`) and rendering the
  pages to PNG (Windows.Data.Pdf, no install) to compare with the office's printouts page by page; numbers were compared
  cell by cell / as multisets against the old workbooks or the engine.
* Old Access tools were read from copies: pyodbc for tables, DAO for query SQL, `Access.Application.SaveAsText` for
  forms / reports / VBA (with the startup form removed and AutomationSecurity = 3). Exported modules are ANSI,
  forms / reports UTF-16. Some old .mdb files (NSSAS2017–2019, SURVEYMANAGER) are password-locked.
* When adding a library, add it to `runtime_requirements.txt` (pinned) — scan imports with `ast.walk` (an import inside a
  function, e.g. lxml in View Schedule, was once missed).
* PowerShell scripts (`setup_runtime.ps1`) are kept ASCII: Windows PowerShell 5.1 misreads UTF-8 without BOM.

## 8. Open items and ideas (not started unless the office asks)

* **DGCES ↔ master list link**: LGD → AS district table per state, DGCES crop → AS crop code table; then Control
  Register / View Schedule / Estimates can use DGCES experiments fully.
* Kerala per-tree crops and Tamil Nadu cotton in 5. Estimates (methods in `../01_estimate_files/`).
* "Import areas from Excel…" in 5 (placeholder; the office will specify).
* Master-list "out of date" marking / restore button (§6, 00).
* RC-7 field descriptions + DBF width checks from `abbreviations.doc` in 7 (offered, declined for now).
* Standalone .exe (bundled Python, pure-Python .mdb reader, PDF without Word) — parked; `run_app.bat` + `runtime\`
  covers "any PC" for now.
* Maximum yields for crop codes that have none (office to enter).

## 9. Reference material in the repository

| Path (from the repo root) | What |
|---|---|
| `01_estimate_files/ASSOFTWARE/*.accdb` | old Access tools: ESTIMATE (with the office's stored TN estimates), YIELD CHECKING, control register, RC7 <year> (validation rules), RC123 |
| `01_estimate_files/ICS_Scheme/AS2.0/AS20xx/` | AS 2.0 software data: NSSAS<year>.mdb whole-year databases, as20.docx form, imports |
| `01_estimate_files/` Kerala / TN cotton workbooks | special estimate methods not yet covered |
| `06_RC_Cleaning.zip` | the RC-7 cleaning script used as a source for 7 |
| `1Annexures(Bi) - p.xlsx` | the office's professional final annexure book (template of 8) |
| `02_testing/` | Gaurav's estimate engine (`02_Estimate_Calc_Py/engine/state_estimator.py` matches the old %SE logic) |

Not in the repository (ask the project owner): the office's original Old\ folder (Annexure workbooks of Bihar K24 / R24,
Checker.exe), the DGCES mapping workbook (26-NSO repo), and the RC-7 field document (its field list is in §5).
