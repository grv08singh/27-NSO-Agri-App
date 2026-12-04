# Krishi-Soft — Design & Development History

Append-only log. Newest entry at the bottom. Each entry: date, what changed, why, files touched.
The current design always lives in [`README.md`](README.md); this file records how it got there.

---

## 2026-11-28 — Initial module-wise design

**What**
- Wrote the full application design in `README.md` from the brief in `rough_prompt`:
  tech stack, folder layout, 3-layer architecture (UI → service → core), shared core helpers,
  app flow, Modules 1–9, data dictionary, module status table.
- Added standing instructions in `CLAUDE.md` (keep README + this history up to date).

**Inputs studied**
- `test-data/01_Master List/` — 22 state folders, ~40 workbooks; 29 standard columns; header
  variants; duplicate and stale-year sheets.
- `test-data/02_ics/NSSAS2025.mdb` — `Sch20RC7` (1,947 rows, states 33 + 34), 16 `Sch20Block*`
  tables, `EXPTMASTER`; blocks linked on `EXPTID`.
- `test-data/06_Schedule_Print_Copy/c03_viewschedule.py` + `as20.docx` — Word export to port.
- `test-data/07_Validation/c04_datavalidation.py` — yield/condition checks + field-sync rules to port.
- `test-data/03_control register/*.accdb`, `test-data/04_estimate/*.accdb` — legacy tables used
  only to propose Modules 7–8.

**Key decisions** (details in README §8)
- Streamlit UI; all CSVs as strings, UTF-8-SIG, atomic writes, upsert by UID.
- Year label `2025-26` is canonical; UID uses end year `2026`; RC7 `YR` (`2025`) read as start
  year so ML and RC7 UIDs match (F1).
- CROPCODE stays 4-digit inside the UID (F2).
- Control Register / NR filter on Master List `SAMPLE`, NR = rows with blank `RC` (F4, F5).
- Block-table UID inherited from RC7 via `EXPTID` (F7).
- `validated/` rebuilt on each validation run (F11).

**Open questions for the owner**: F1, F2, F3 (stale years), F9 (crop/yield reference files),
F12 (Modules 7–9 spec), F13 (24 home tiles).

**Code**: none yet.

---

## 2026-11-28 — Owner decisions: expected year, crop_info.csv, tkinter UI

**Decisions from the owner**
- **Unexpected years (F3)**: Master List rows whose YEAR differs from the year in the file name
  are **not imported**; they are listed in a red on-screen "Master List has errors" panel
  (also saved to `artifacts/z99_logs/`). Added as step 4 of Module 1.
- **crop_info.csv (F9)**: supplied by the owner at `artifacts/a00_common_db/crop_info.csv`
  (`STATE, SEASON, CROPCODE, CROPNAME, CROP_CD, CROP_NM, MAX_WEIGHT`). M1 looks up `CROP_NM`
  on STATE + SEASON + CROPCODE; M6 uses `MAX_WEIGHT` as the maximum yield. The planned
  `yield_limits.csv` is dropped; `tools/seed_common_db.py` now builds only `state_info.csv`.
- **UI = tkinter/ttk** (replaces Streamlit): Treeview tables, Combobox dropdowns, Notebook tabs
  for blocks, Entry-overlay cell editing, background worker thread for long jobs. New UI helpers
  `ui/app_state.py`, `ui/main_window.py`, `ui/table.py`, `ui/worker.py`.

**New findings**
- F14: duplicate keys in crop_info (`33,1,1211` and `33,1,1212` are both MAIZE and COTTON_A).
- F15: crop_info `CROP_CD` is 2-digit padded (`03`); the brief's rule gives `3`.
- F16: reading `NSSAS2025.mdb` with the Access ODBC driver rewrote the file → M2 must read a
  temp copy. (The sample file in `test-data/` is currently modified by this; restore with git.)
- F17: `MAX_WEIGHT` unit not stated; no minimum column.
- F18: crop_info covers only Tamil Nadu (seasons 1, 4).

**Files**: README.md (§1, §2, §3, §4.4, §5, M1, M2, M3, M5, M6, §8, §10), DESIGN_HISTORY.md, CLAUDE.md.

---

## 2026-11-28 — Development: core, shell and Modules 1–6

**Owner instructions**: build module by module; Modules 7+ details come later; keep all file paths in a
config file, not in code.

**Built**
- `config.toml` + `krishi_soft/config.py`: every folder/file name; `KRISHI_CONFIG` env var or
  `config.use()` switches config (tests use a temp one). `core/paths.py` is the only path builder.
- Core: `codes, years, uid, csv_store, report (RunReport), lookups, repo, schedule_rules, log`.
- M1 `reader.py` + `service.py`; M2 `mdb_reader.py` (reads a temp copy) + `excel_reader.py` stub +
  `service.py`; M3, M4, M5 (`docx_export.py` ported from c03), M6 (`rules.py` registry).
- tkinter UI: `ui/main_window.py, home.py, page_base.py, app_state.py (app.ctx), table.py,
  components.py, worker.py`; module pages; `modules/registry.py`; placeholders for 7, 8, 9.
- `resources/as20.docx`, `requirements.txt`, `pytest.ini`, 15 tests (all pass).
- `.gitignore`: `artifacts/*` ignored except `artifacts/a00_common_db/` (keeps the owner's crop_info.csv).

**Checked on the real sample data** (sandbox copy, not the repo folders)
- M1: all ~40 workbooks in 42 s; 22 states, 2025-26; re-import → every row UNCHANGED.
- M2: sample `.mdb` in 1.7 s; all 1,880 TN 2025-26 schedule UIDs match the Master List; `.mdb`
  byte-identical after import.
- M3 (TN): Central 1,200 planned / 1,170 received; State 780 / 710. M4: 30 + 70 NR.
- M5: Word export fills every placeholder; WEIGHT edit updates NETWEIGHT, QTYG, QTYP.
- M6: 1,729 of 1,880 passed.
- UI driven programmatically through Home → workspace → every module.

**Decisions made while building** (README §8)
- F19 bilingual headers → text before `/`. F20 non-numeric UID parts → row rejected.
- F21 AFF may hold several codes; RC7 AFFECT = first code. F22 numeric comparison with tolerance.
- F8 schedules of a year with no Master List are not imported (ERROR), matching the Master List rule.
- F14 duplicate crop_info keys reported as errors and treated as unknown; import continues.
- `state_info.csv` is filled automatically by M1 (no seed tool); editable for names / tile order.
- `tk.Tk` already has `state()`, so the shared Year/State object is `app.ctx`.

**Files**: all of `krishi_soft/`, `app.py`, `config.toml`, `tests/`, `resources/`, README, CLAUDE.md.

---

## 2026-11-28 — Owner decisions: CROP_CD format, MAX_WEIGHT unit, crop_info fixed

- **F15 CROP_CD = 2 digits** (`0311 → 03`, `1400 → 14`): `core/codes.crop_cd()` now returns the first
  2 digits of the 4-digit code. Tests updated.
- **F17 MAX_WEIGHT is in grams**, the same unit as NETWEIGHT; Module 6 compares them directly
  (no code change). All MAX_WEIGHT values in crop_info.csv are still blank → check skipped per crop.
- **F14 duplicates removed by the owner** (MAIZE moved to 0611/0612). Duplicate detection kept.
- New check: M1 warns when a crop_info `CROP_CD` differs from the computed value (found: 0611/0612
  MAIZE carry `12`; the app uses `06`). `lookups.CropInfo.crop_cd_messages()`.
- Re-import on the sandbox: Tamil Nadu 590 rows updated (new CROP_CD / CROP_NM), 1,390 unchanged.

**Files**: krishi_soft/core/codes.py, core/lookups.py, modules/m01_master_list/service.py, tests, README §4.2, §4.4, §8.

---

## 2026-11-28 — crop_info MAIZE CROP_CD corrected; MAX_WEIGHT deferred

- Owner corrected MAIZE `0611/0612` CROP_CD to `06` in crop_info.csv.
- MAX_WEIGHT values will be filled later; the functionality that uses them will be built in upcoming
  modules (Module 6's above_max rule stays and activates once values exist).

---

## 2026-11-28 — Agriculture theme for the whole UI

**Owner request**: apply an agriculture theme and beautify the app.

- New `krishi_soft/ui/theme.py`: palette (wheat cream, leaf green, harvest gold, soil brown), `clam`-based
  ttk styles for every widget, `FieldBanner` (canvas landscape with sun, hills, furrows, wheat, leaf logo),
  `draw_leaf` / `draw_wheat`, generated window icon.
- Home: tall banner, *Agricultural year* and *Master List* cards, "Select a State" section with count.
- Workspace: compact banner showing *State · Year*, gold toolbar, dark-green sidebar with active module.
- Pages: leaf + gold-rule headers; M5 search form in a card; M6 result as a coloured banner.
- Tables: striped rows, font-measured column widths; report window with Close always visible and the
  ERROR column second. Status bar progress shown only while a task runs. DPI awareness in `app.py`.
- Checked with screenshots of Home, Control Register, schedule view, search, validation and report window.

**Files**: ui/theme.py (new), ui/main_window.py, ui/home.py, ui/components.py, ui/table.py,
m05 page, m06 page, core/report.py, app.py, README §2, §5.1.

---

## 2026-11-28 — Double-click shortcut

- `tools/create_shortcut.ps1` creates `Krishi-Soft.lnk` in the project folder and on the Desktop:
  target `.venv\Scripts\pythonw.exe "app.py"`, working folder = project, icon `resources/krishi_soft.ico`
  (new, leaf on harvest-gold disc). `*.lnk` git-ignored (absolute paths); rerun the script after moving.
- `app.py`: sets the working folder itself; start-up errors go to a message box + log (pythonw has no console).
- Verified: launching the Desktop shortcut opens the "Krishi-Soft — Crop Cutting Experiments" window.

---

## 2026-11-28 — Module 3: Season dropdown

**Owner request**: the Control Register home screen must offer a dropdown of the seasons available in
the state and show data for the selected season only.

- `service.seasons(state, year)` lists (SEASONCODE, SEASONNAME) from the Master List; `for_season()`
  filters on the Master List `SEASONCODE`; `central_summary` / `state_summary` take `season`.
- `ControlRegister` now keeps the joined table and returns `central(season)` / `state(season)`;
  `CR_RC7.csv` stays all-season (Module 4 depends on it).
- Page: Season card (`1 · KHARIF`, …) left of the tile; captions show the season; switching season
  re-filters without rebuilding; Year/State change reloads seasons and clears tables.
- New test `test_control_register_per_season` (16 tests pass). Checked on screen: Tamil Nadu Kharif
  640 + Rabi 560 = 1,200 planned (matches the earlier all-season total).

**Files**: modules/m03_control_register/service.py, page.py, tests/test_m03_to_m06.py, README Module 3.

---

## 2026-11-28 — Module 3: Crop-Wise Control Register

**Owner request**: add a tile "Crop-Wise Control register" showing the same data grouped by crops.

- `service.crop_summary(joined, sample, season)`: one row per CROPCODE (+ CROPNAME) with Plan, Received,
  Harvested, Missed, Lost, Rejected, NR and a TOTAL row; `ControlRegister.central_by_crop()` /
  `.state_by_crop()`.
- Page: second tile *Crop-Wise Control Register*; the season dropdown applies to both views; season
  change keeps the current view; every tile click rebuilds (fresh data).
- Crop name = Master List CROPNAME (crop_info CROP_NM merged JOWAR_UI/JOWAR_IR into "JOWAR").
- Central and State tables now sit in a vertical Panedwindow (3:2, draggable) so the State crop list
  is readable.
- New test `test_crop_wise_control_register` (17 pass). Screen check: Tamil Nadu Kharif 18 crops,
  TOTAL 640 / 631 / NR 9 — same as the RO view.

**Files**: modules/m03_control_register/service.py, page.py, tests/test_m03_to_m06.py, README Module 3.

---

## 2026-11-28 — Module 3: State sample beside Central sample

**Owner request**: show the State sample to the right of the Central sample instead of below it.

- Page: horizontal Panedwindow — Central left, State right; divider kept centred until the user drags it.
- To fit both tables without sideways scrolling: `DataFrameTable(fit=True)` (columns shrink to the pane,
  minimum = heading / contents), code + name merged into one display column on this page
  (`Regional Office` = "331 COIMBATORE", `Crop` = "0311 JOWAR_UI"; service output and CSVs unchanged),
  sidebar slightly narrower, and the main window now opens maximised.
- Checked at 1920x1080 (maximised: all 18 crops + TOTAL, every column) and at 1320x840 (all columns
  visible, a few headings clipped by a letter). 17 tests pass.

**Files**: modules/m03_control_register/page.py, ui/table.py, ui/main_window.py, README Module 3 + §5.1.

---

## 2026-11-28 — Module 4: crop and district names in the NR files

**Owner request**: add CROP_NM (from crop_info.csv) and District Name (from the Master List) to the
NR output CSVs.

- `Central_NR.csv`: SEASONCODE, RONAME, CROPCODE, **CROP_NM**, DISTRICT, **DISTRICTNAME**, SELORDER, EXPT.
- `State_NR.csv`: SEASONCODE, CROPCODE, **CROP_NM**, DISTRICT, **DISTRICTNAME**, SELORDER, EXPT.
- Sort order unchanged (CENTRAL_SORT / STATE_SORT kept separate from the output columns).
- CROP_NM is looked up fresh in crop_info.csv at NR time (not the value stored at Master List import).
- Sample (Tamil Nadu 2025-26): 30 Central + 70 State NR rows; 44 have blank CROP_NM because Rabi
  (season 4) crops 0411, 1811, 1812, 3611, 3711, 4211, 4411 are not yet in crop_info.csv.
- Test `test_nr_lists` extended (17 pass).

**Files**: modules/m04_nr/service.py, tests/test_m03_to_m06.py, README Module 4.

---

## 2026-11-28 — Module 1 generates crop_info.csv automatically

**Owner request**: while importing the Master List, generate crop_info.csv automatically.

- `lookups.add_missing_crops()`: appends every STATE + SEASONCODE + CROPCODE found in the import that
  crop_info.csv does not list; creates the file if missing. New row: CROPNAME = most common Master List
  name, CROP_CD = first 2 digits, CROP_NM = `default_crop_nm()` (upper case, irrigation tag `_UI`/`_IR`
  removed, stray spaces dropped: JOWAR_UI → JOWAR, COTTON_UI_A → COTTON_A, 'PADDY_ HY_IR' → PADDY_HY),
  MAX_WEIGHT blank.
- Never changes, removes or reorders existing rows (owner's CROP_NM / MAX_WEIGHT kept). Runs before the
  CROP_NM lookup, so new crops get names in the same import. Report tab "crop_info.csv — added".
- Sample (all test Master Lists): 28 → 258 rows (230 added, 22 states), existing rows byte-identical,
  "not in crop_info" warnings gone. Owner may want to rename R & M / R&M (Haryana, Rajasthan Rabi 1700).
- 2 new tests (19 pass).

**Files**: core/lookups.py, modules/m01_master_list/service.py, tests/test_m01_master_list.py, README §4.4, Module 1.

---

## 2026-11-28 — Module 1 generates district_info.csv; no duplicate rows in reference files

**Owner requests**: generate `artifacts/a00_common_db/district_info.csv` while importing the Master List;
make sure there are no duplicate rows.

- New `district_info.csv` (name in config.toml `[files] district_info`, `paths.district_info_file()`):
  STATE, STATENAME, DISTRICT, DISTRICTNAME, HDISTRICTNAME — one row per STATE + DISTRICT.
  Name = most used Master List spelling (case/space variants counted together); STATENAME from
  state_info.csv; a WARNING lists other spellings when a district is first added.
- `lookups._merge_info()` now shared by crop_info and district_info: keeps one row per key (first kept,
  later repeats removed and reported as WARNINGs), appends only unknown keys, never edits other rows,
  writes once. `add_missing_crops()` / `add_missing_districts()` return `InfoUpdate(added, dropped, conflicts)`.
  Behaviour change: a duplicate key in crop_info.csv is now removed (first row kept) instead of being
  treated as unknown.
- Sample: district_info 624 rows (22 states), crop_info 258; 0 duplicate keys in both; second import
  adds nothing. 24 districts are spelt differently across files (e.g. GURGAON / GURUGRAM).
- Tests: district file build, duplicate removal, crop test updated (21 pass).

**Files**: config.toml, core/paths.py, core/lookups.py, modules/m01_master_list/service.py,
tests/test_m01_master_list.py, README §2, §4.4, Module 1.

---

## 2026-11-28 — Module 6: CROPER column / QTYP = 100000 x QTYG / CROPER rule — reverted

- Tried: CROPER column in validation_failed.csv and skipping QTYG/QTYP errors when
  QTYP = 100000 x QTYG / CROPER. Reverted at the owner's request before release; code and tests are
  back to the previous behaviour (no README change was made).

---

## 2026-11-28 — Module 2: YR stored as the end year

**Owner request**: while importing schedules, when YR is 2025 for agri year 2025-26 store 2026; same
pattern for all years.

- `_keyed_rc7()`: UID and year folder still computed from the received YR (start year); afterwards
  `YR = uid_token(label)` (end year), e.g. 2025 → 2026, 2024 → 2025. No other module re-reads YR as a
  start year, so Control Register / NR / Validation are unaffected (validation_failed.csv now shows 2026).
- Sample re-import: Tamil Nadu 1,880 + Puducherry 60 rows, all YR = 2026, all UIDs in the Master List;
  old YR = 2025 rows replaced.
- New tests/test_m02_import_schedules.py (23 tests pass).

**Files**: modules/m02_import_schedules/service.py, tests/test_m02_import_schedules.py, README §4.1, Module 2.

---

## 2026-11-28 — Module 6: CROPER shown in the failed-schedule list

**Owner request**: when showing error rows, also show CROPER from Sch20RC7 for that row.

- `SCHEDULE_COLUMNS` now ends with CROPER (after EXPNO); on-screen list and validation_failed.csv:
  STAT, YR, SESON, ST, CROPCODE, DIST, VILL, EXPNO, CROPER, ERROR_FIELD, ERROR.
- Display only — no check changed (the earlier QTYP = 100000 x QTYG / CROPER exemption stays reverted).
- Sample: 1,729 of 1,880 passed (unchanged); CROPER mostly 100, some 20–98, blank in 87 error rows
  (blank in the received RC7).

**Files**: modules/m06_validation/service.py, tests/conftest.py, tests/test_m03_to_m06.py, README Module 6.

---

## 2026-11-28 — Module 6: ignore errors and add schedules to the validated list

**Owner request**: after showing errors, allow selecting one, several or all rows, ignore the errors and
add the schedules to the validated CSVs.

- `service.ignore_errors(state, year, uids)`: appends all current errors of those schedules to
  `ignored_errors.csv` (new `[files] ignored_errors` in config.toml, `paths.ignored_errors_file()`;
  columns IGNORED_ON, UID + failed-list columns; de-duplicated) and validates again.
- `validate()`: errors matching UID + ERROR_FIELD + exact ERROR in ignored_errors.csv do not count;
  schedules with only ignored errors pass (`ValidationResult.ignored`); a new, different error makes the
  schedule fail again. `ValidationResult.failed` carries a UID column (not written to validation_failed.csv).
- UI: multi-select failed table (`DataFrameTable(multi=True)`, `selected_indices()`, `select_all()`,
  hidden columns), Select all / Clear selection / *Ignore errors → add to validated* (confirmation),
  live "n rows — m schedules" label, banner shows "(k with ignored errors)".
- Selecting any row of a schedule ignores all of that schedule's current errors (the whole schedule is
  added to validated).
- Sample: ignoring 4 rows (2 schedules) → 1,729 → 1,731 passed, 151 → 149 failed. New test (24 pass).

**Files**: config.toml, core/paths.py, ui/table.py, modules/m06_validation/service.py, page.py,
tests/test_m03_to_m06.py, README §2.1, Module 6.

## 2026-11-28 — Module 4: season dropdown and season filter

**What / why**: owner asked for a season dropdown in Generate NR, applied as a filter in code.
- `m04.service.generate(state, year, today, season=None)` filters the joined CR_RC7 rows with
  Module 3's `for_season()` (Master List SEASONCODE, leading zeros ignored) before building the lists;
  `None` = all seasons (previous behaviour). `seasons()` is reused from Module 3.
- Output: all seasons stay in `<date>/`; one season goes to `<date>/Season_<code>/` (new `[files]
  nr_season_dir = "Season_{season}"`; `paths.nr_dir/central_nr_file/state_nr_file` take an optional season),
  so a season run does not overwrite the all-season files of the same day.
- UI: Season card (All seasons + each season; single-season states preselect it) like Module 3; list
  captions show the season; changing the season clears the lists.
- Sample (Tamil Nadu): all 30 central / 70 state; Kharif 9 / 22; Rabi 21 / 48. New test (25 pass).

**Files**: config.toml, core/paths.py, modules/m04_nr/service.py, page.py, tests/test_m03_to_m06.py,
README §5 tree, Module 4, §9.
## 2026-11-29 — Module 7 Crop Estimates designed and built (7.1 – 7.4)

**What / why**: owner asked to read `rough_prompt` and design + develop Module 7 (four sub-modules).
- **Reverse engineering**: `ESTIMATE.accdb` (copy in the scratchpad, never the test-data file) read with
  DAO (65 queries) and Access automation `SaveAsText` (17 forms, 4 reports, VBA, embedded button macros).
  The button macros give the order of queries; the report control sources give yield, variance and %SE.
  The T-test / Confidential workbooks were read cell by cell with openpyxl (formulas + values).
- **Verification**: a scratch script rebuilt each estimate stored in the accdb's `estimate final table`
  from its own experiments (`total estimate`) and areas. 85 of 101 match Access in every district column.
  The other 16 differ only because the accdb's experiment table holds duplicate / later-edited rows.
  Unit tests pin two Puducherry estimates (yield 2423 / variance 53161 / 9.5 %; 2691 / 39189 / 7.4 %) and
  the T-test workbook numbers (double-fold 2326 / 30879 / 7.55 %, pooled 2471 / 9884 / 4.02 %, t = 0.82,
  1.16, 0.21, 1.0; single-fold 3545 / 19736 / 3.96 %).
- **Design**: package `m07_estimates/` — `calc.py` (pure Access port), `data.py`, `selection.py`, `prepare.py`
  (7.1), `info.py` (7.2), `ttest.py` (7.3), `confidential.py` (7.4), `store.py`, `excel.py`, one page per
  sub-module + `page_common.py`. Output folder `a07_Estimates/<State>/<Year>/<Season Name>/` with
  `<Crop Code>.xlsx`, `All_Est_Values.csv`, `district_area.csv`, `<Crop_Nm>.xlsx`, `<Crop_Nm>.csv`
  (README Module 7 has the full layout).
- **Registry / navigation**: `ModuleSpec(key, title, page, parent)`; heading *7 Crop Estimates* with
  indented sub-modules 7.1 – 7.4 (new styles `NavSub.TButton`, `NavSubActive.TButton`, sidebar width 28);
  `show_module()` accepts "7" / "7.2" and calls the page's `on_show()`; the selection is handed to the next
  sub-module through `app.est_ctx`.
- **Core additions**: `years.shift_label()` (previous year), `lookups.set_crop_values()` (writes the ratios
  back to crop_info.csv), `CropInfo.value()`, `paths.estimates_dir()` and the five a07 file paths; config
  `[artifacts] estimates`, `[files] estimate_workbook, all_est_values, district_area, crop_workbook,
  crop_values`.
- **UI fix**: `DataFrameTable` edits the right column when some columns are hidden.
- **Decisions** E1 – E8 in README §8 (village definition, rejected schedules, receipt status from the
  imported RC7, cf of merged districts, area of districts without experiments, `All_Est_Values.csv` name,
  area units, % S.E. decimals). Cotton and Kerala whole-year crops are refused with a message (brief: later).
- Tests: `tests/test_m07_estimates.py` (6 tests; 31 pass). UI driven on the sandbox copy: 7.1 → 7.2 →
  7.3 → 7.4 for Tamil Nadu Kharif Jowar (double-fold) and Paddy Kar (single-fold).

**Files**: config.toml, core/paths.py, core/years.py, core/lookups.py, modules/registry.py,
modules/m07_estimates/* (new), ui/main_window.py, ui/theme.py, ui/table.py, tests/test_m07_estimates.py,
README §2, §2.1, §3, §5, Module 7, §8, §9.
## 2026-11-29 — Module 7.1: compact picker, Basic Data (BD), Area Sheet and reports exactly as ESTIMATE.accdb

**Request**: "In module 7.1, 1) reduce the height of field selection part by 1 cm …, Season, Sample and Crop
selection side by side; 2) rename Experiments to "Basic Data (BD)"; 3) tick mark instead of cross, and tick
boxes for the crop codes instead of Ctrl-selection; 4) the Area Sheet is not exactly like ESTIMATE.accdb —
information flow and calculations have to be exactly the same for all tabs from Area Sheet to the end."

**What / why**
- **Picker** (`page_common.Picker`, used by 7.1 – 7.4): Season | Sample | Crop side by side in one row; crop
  codes are a tick-box grid (`TickGrid`, 4 columns, scrolls after 3 rows). 7.1 status / warnings moved to the
  bottom bar, Submit is a compact tile (`Small.Tile.TButton`). The selection row went from about 165 to about
  88 px on a 125 % screen, so the tabs get that much more height.
- **Tick boxes**: `theme._tick_checkbuttons` replaces the clam indicator (a cross) with drawn images — a green
  box with a white tick — for every `ttk.Checkbutton`.
- **Reverse engineering, second pass**: the Access forms and reports were exported to PDF (Access COM
  `DoCmd.OutputTo`) and compared with the screen; the area-sheet queries (`Copy Of Query2`, `Query4`,
  `variance`, `copy of merge`, `Copy of finalestimatequery`, `finalquery`) and the form's VBA were re-read.
  Findings that changed the port:
  - the area sheet lists only districts **with harvested experiments**; it holds **ratios for each district**
    (conversion factor, driage ratio, recovery ratio, pre-filled from the setting form);
  - merging is entered on the **absorbing** district (merge dist code = the district to add) and the
    absorbed district gets merge dist code **1** (row zeroed; the VBA sets its ratios to 0); cf is summed;
  - village = O/S `01`–`30` with 1 or 2 experiments, O/S taken within the district (E1 now as Access);
  - `central harvest` does not filter REJ (E2 now as Access);
  - flow BD → SAVE AND NEXT → AREA SHEET → NEXT → INTERMEDIATE TABLE → NEXT → variance → NEXT → %se → NEXT →
    COMPILED DATA (report `BASIC DATA`).
- **calc.py** rewritten on these rules (`district_stats`, `check_sheet`, `final_table`, `reports`); a missing
  area propagates as Null like Access. Checks refuse what Access would silently miscount (merge source
  without code 1, code 1 without a target, a district merged twice, non-numbers).
- **prepare.py**: pages are lists of blocks (`page_blocks`) shown on screen by `PageView` and written to the
  workbook by `excel.py` — Access captions, header fields (year, crop, STATE, driage ratio, season, sample,
  prepared by, recovery ratio), numbered Variance columns, the (%) S.E. formula sheet with the values put in,
  Compiled Data boxes and id. Access labels: single = CENTRAL / STATE + CROPNAME, else COMBINED, sample 12,
  crop `<CROP_CD>00`.
- **page_prepare.py**: tabs *Basic Data (BD) · Area Sheet ✎ · Intermediate Table · Variance · % S.E. ·
  Compiled Data*, each with NEXT; Submit stops at BD like Access (no automatic calculation); typing a ratio
  copies it to every district; editing merge dist code fills the name and applies code 1; later area edits
  disable the report tabs until NEXT.
- **data.py**: `basic_data()` (ESTIMATE BD columns + the form's AFF / COND check); HARVESTED without the REJ
  filter. **store.py**: `district_area.csv` keeps `MERGE_CODE, MERGE_NAME` (was `MERGE_INTO`).
- **excel.py**: `fields` blocks take pairs per row; `table` blocks take captions and a numbered header row.
  **ui/table.py**: `set_df(headings=, numbered=)`, `set_cell()`, `last_edit`.

**Verification**: every estimate stored in ESTIMATE.accdb — final table rebuilt from the stored district
figures and area sheets: 151 / 151 match (merges and combined included); district figures from the
experiments: 86 / 101 (the 15 others have duplicated / edited experiment rows in the accdb). New tests: the
Access 1600 COMBINED estimate with a merge (yield 4242, Σ area 65, Σ avy·area 275726, variance column totals)
and the village rule / area-sheet checks. 32 tests pass. UI driven on the sandbox (C+S Jowar, merge, all tabs).

**Files**: `krishi_soft/modules/m07_estimates/{calc,prepare,data,store,excel,page_common,page_prepare,
page_info,page_ttest,page_confidential}.py`, `krishi_soft/ui/{theme,table,components}.py`,
`tests/test_m07_estimates.py`, `README.md` (Module 7.1, E1/E2/E4/E5, status).

## 2026-11-29 — Module 7: entry boxes on the Area Sheet, Excel print layout, 7.2 as the Access form on one page

**Request**: "in module 7.1, 1) Area, Merge Dist Code, Merge District Name already enabled for editing (white
box, single click puts the cursor); 2) district codes saved as text in the Area Sheet of the Excel file (05 was
text, 12 a number); 3) every sheet landscape, A4, 'Fit All Columns on One Page'; Variance and % SE columns no
wider than needed; 4) Information Accompanying shown exactly like the Access form, on one page, entry fields
editable from the start."

**What / why**
- `ui/form_grid.py` (new): `GridTable` draws form-style tables (headings, read-only boxes, white `Entry` boxes
  that are always editable; `on_edit` per keystroke, `on_commit` when leaving a box) and `ScrollFrame`. Cells are
  `core/cells.Cell` (no tkinter) so a service can describe a form and the screen and Excel both use it.
- **7.1 Area Sheet** now a `GridTable`: area, merge dist code, merge district name and the three ratios are entry
  boxes. Merge district name is free text as in Access: filled from the code when the code box is left, then
  editable (`prepare.normalise_sheet` only fills a blank name). Merge logic runs when the code box is left, not
  per keystroke (typing "10" passes through "1").
- **Excel** (`excel.py`): every sheet (also sheets already in the file) gets A4, landscape, fit to 1 page wide
  (`fitToWidth 1, fitToHeight 0`), narrow margins, centred. Widths: from the values and the longest word of a
  heading (headings wrap; row height set); header fields of pages with tables are "label: value" boxes merged
  over the columns they need, so a narrow column like "ni-mi" is not widened by "recovery ratio". Table option
  `text` keeps code columns as text, left aligned (Area Sheet: CROPCODE, DISTRICT, merge dist code; BD: season,
  crop, sample, state, district, O/S, EXPT). Old `Experiments (…)` sheets are dropped when 7.1 rewrites the book.
- **7.2** re-ported from the form (controls and formulas re-read; form exported to PDF for the layout):
  `info.layout()` describes the form's sections as cells; `page_info` places them like the form (header + 5-year
  table left, receipt + yield classes right, ancillary, crop condition | reasons, dates | ID) on one scrolling
  page; previous-year boxes, the 5-year table, prepared by and dates are entry boxes; previous PLANNED,
  percentages and cum. % recalculate while typing. Formulas now as the form: ANALYSED = harvested − rejected,
  NOT RECEIVED = no schedule, ancillary % over all harvested rows (Text204), yield classes by the form's
  `< 1001 / < 5001 …` DCounts, previous PLANNED = sum of its parts, ID = state+season+sample(1/2/3)+crop00+year.
  The previous-year estimates and CES (needed by 7.3 / 7.4, not on the Access form) are one extra box below the
  form. `info.save(ia, values)` takes the entry boxes; the IA sheet is written from the same layout.

**Verification**: 32 tests pass (new checks: print set-up of every 7.1 sheet, district codes text + left in the
Area Sheet, previous PLANNED = sum, ID). UI driven on the sandbox: Area Sheet boxes are `Entry` widgets, white;
7.2 previous values typed → PLANNED 56, %OF ANALYSED 89; save writes JOWAR.xlsx / JOWAR.csv; no errors.

**Files**: `krishi_soft/core/cells.py`, `krishi_soft/ui/form_grid.py` (new); `krishi_soft/modules/m07_estimates/
{info,page_info,page_prepare,prepare,excel}.py`; `tests/test_m07_estimates.py`; `README.md` (Module 7 code +
Excel, 7.1 Area Sheet, 7.2).

## 2026-11-29 — Module 7: read-only ratios, workbook sheet order, All_Crops.csv, 7.2 exactly as IA.pdf

**Asked** (owner): 7.1 — conversion factor / driage ratio / recovery ratio on the Area Sheet not editable (like
CROPCODE); workbook sheets in the order Compiled Data → Intermediate Table → % SE → Variance → Area Sheet → Basic
Data (BD); `<Crop_Nm>.csv` becomes `All_Crops.csv` with one row per crop estimate. 7.2 — the screen exactly as
`test-data/04_estimate/IA.pdf`, no table that is not on it; 5-year table = the 5 previous years with ICS
`yield(%SE)` and CES `CES_yield(CES_%SE)` fetched and editable, CES saved back to `All_Crops.csv`; previous-year
values fetched and editable; ID renamed `ID[State_Year_Season_Sample_CropCode(2-digit)]`, filled dynamically;
due / submission dates editable and saved; YEAR, STATE, CROP, SEASON, SAMPLE, PREPARED BY pre-filled and
editable; workbook `<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx`; IA sheet as the PDF, A4 landscape, Fit Sheet on
One Page.

**Done**
- 7.1: `prepare.AREA_EDITABLE` = area, merge dist code, merge district name; the ratio columns are read-only
  boxes that still follow the ratio fields and code 1 (`page_prepare._sheet` reads every box with `get`).
  `prepare.WORKBOOK_ORDER` orders the sheets per sample tag (C, S, C+S); the screen tabs keep the Access order.
- Storage: `config.toml` `all_crops = "All_Crops.csv"` (replaces `crop_values`), `crop_workbook =
  "{crop_cd}_{season_name}_{crop_nm}.xlsx"`; `paths.all_crops_file`, `paths.crop_workbook_file(…, crop_cd,
  crop_nm)`. `store`: `CROPS_COLUMNS`, `make_id`, `all_crops`, `crop_row(s)`, `ces_of`, `latest_ces`,
  `update_crop_rows` (key SEASON_CODE + CROP_CD + SAMPLE; writes only the given columns, so 7.2 and 7.3 fill
  the same row). The RECORD = IA / ESTIMATE rows are gone: 7.2 writes `IA_<count>`, dates, prepared by, CES;
  7.3 writes the estimate and T-test columns. `All_Est_Values.csv` stays the 7.1 result file (input of 7.3).
- 7.2: `core.cells.Form` / `Placed` (boxes on a grid of equal columns) — `info.layout()` places every box of
  IA.pdf (52 columns × 32 rows, coordinates measured on the PDF); `ui.form_grid.FormSheet` draws it (PDF
  colours: blue headings, green entry boxes, pink footer), `excel._write_form` writes it with merged cells and
  `fitToHeight 1` (kept when other sub-modules rewrite the book). The previous-year estimates / CES box is
  removed (§8 E9). Year boxes re-fetch ICS / CES when a different year is typed. `info.form_id` builds the ID
  from the header boxes (§8 E10). Save: current row, previous-year counts (typed / changed), CES of each
  changed year on every row of the crop in that year, changed ICS → YIELD, PCT_SE, VARIANCE = (Y·%SE/100)², SE.
- 7.3 / 7.4 read `All_Crops.csv`; CES = this year's or the latest of the 5 years before (`store.latest_ces`).

**Verification**: 32 tests pass (flow test rewritten: 5-year table pre-filled `1000(5.20)` / `987(2.93)`,
ID `33_2025-26_1_3_03` and its update from the SAMPLE box, bad CES refused, CES `1521(3.91)` saved as
1521 / 3.91, previous counts read back, 7.3 keeps the 7.2 columns, one row per estimate, IA sheet
`fitToHeight 1`, 7.1 sheet order). UI on the sandbox: Area Sheet ratio cells are labels; 7.2 drawn as IA.pdf,
typing recalculates, Save writes `03_KHARIF_JOWAR.xlsx` + `All_Crops.csv`; Excel exports the IA sheet as one
page.

**Files**: `config.toml`, `krishi_soft/core/{paths,cells}.py`, `krishi_soft/ui/form_grid.py`,
`krishi_soft/modules/m07_estimates/{store,info,page_info,prepare,page_prepare,ttest,confidential,excel}.py`,
`tests/test_m07_estimates.py`, `README.md` (layout, config, Module 7 files, 7.1, 7.2, 7.3, 7.4, §8 E6, E9, E10,
§9).

## 2026-11-29 — Module 7: <Crop_cd>.xlsx, sample as selected, Estimate ID, district_area text codes, 7.2 tweaks, 7.3 as the T-test sheets

**Asked** (owner): 7.1 — workbook `<Crop_cd>.xlsx`; every sheet shows the sample as selected ("Combined" when
both); Compiled Data id = the Estimate ID of 7.2; `district_area.csv` with the 4-digit crop code as text and the
2-digit crop code. 7.2 — open with defaults (not the 7.1 selection); `NA` allowed in ICS / CES yield; footer
"NSO (FOD), AGRICULTURAL STATISTICS WING"; slightly larger font. 7.3 — calculations and UI reverse engineered
from the sheets comb('c) / comb('S) / pool(p) of the single- and double-fold T-test workbooks; every T-test tab
saved to its own sheet of the crop workbook.

**Done**
- 7.1: `config.toml` `estimate_workbook = "{crop_cd}.xlsx"`, `paths.estimate_workbook_file(…, crop_cd)`.
  `prepare.sample_name` = Central / State / Combined (as selected), `sample_code` 1 / 2 / 3, `estimate_id` =
  `store.make_id` (as 7.2). `prepare.sheet_name` = `<page> (<sample>[ <varieties>])` (varieties = last two
  digits of the selected codes when not the whole crop; short tag over 31 characters) and `sheet_order` (sample,
  varieties, then Compiled Data → … → Basic Data (BD)); BD and Area Sheet got the header line year / crop /
  season / sample. `store`: `district_area.csv` gains `CROP_CD`; code columns `SAMPLES, CROP_CD, CROPCODES,
  DISTRICT, MERGE_CODE` written as `="…"` (`excel_text`) and read back plain (`plain_text`, `_area_file`).
  `excel.sheet_names` closes the read-only workbook (it kept the file locked, so a rewrite failed).
  `page_prepare` finds the area table block by kind (the page has a header block now).
- 7.2: `page_info.on_show` removed (no hand-over from 7.1). `info.NA` / `NA_WORDS`: `with_se`, `parse_with_se`
  accept NA, saved as `NA`; `store.latest_ces` and 7.4 `ready` skip non-numbers. Footer changed. Font 10 pt.
- Form machinery generalised: `core.cells.Cell.style`, `KIND_STYLE` / `style_of` (fill, bold, border box / none /
  bottom / top, size, underline), `Form.widths / heights / hidden_rows / font_size / indent`; `FormSheet` and
  `excel._write_form` draw / write any Form (fraction lines, hidden rows, per-column widths); labels starting
  with "=" are written as text.
- 7.3: `ttest_sheets.py` (`comb_form`, `pool_form`) places every box of the sheets (rows / columns as the
  workbooks; single-fold hides rows 1-4, 7-10, 15-16, 24-36 as the sheets do; n-fold adds variety rows).
  `ttest.xround` = Excel ROUND for Y, V, S.E., % S.E., t; `add_tests`, `sheet_inputs`, `sheet_form`;
  the tabs show the forms; sheets T-test Central / State / Pooled are those forms. The Inputs tab is gone (its
  values are on the sheets: data for confidential sheet, FOR T TEST).

**Verification**: 33 tests pass (new `test_ttest_sheets_match_workbooks`: double-fold Central / State / Pooled and
single-fold Central reproduce the workbook values box by box — 2539, 14538, 120.57, 4.75, t 0.35 / 3.23
Significant; 2326, 30879, 175.72, 7.55; 2471, 9884, 99.42, 4.02, t 0.21 / 3.17 / 1; single 3529, t 1.03 / 0.6,
CES variance 2983 — hidden rows and one-page print in the written sheet; flow test: `03.xlsx`, sheet names and
order, sample on every sheet, id `33_2025-26_1_1_03`, `district_area.csv` text codes, NA saved and read back,
footer). Sandbox: 7.1 × 4 runs → `03.xlsx` with 24 sheets in order; 7.2 opens blank; 7.3 double-fold Jowar
shown as the sheets; Excel export of T-test Central shows `= √` (not `#NAME?`).

**Files**: `config.toml`, `krishi_soft/core/{cells,paths}.py`, `krishi_soft/ui/form_grid.py`,
`krishi_soft/modules/m07_estimates/{prepare,page_prepare,store,excel,info,page_info,ttest,ttest_sheets (new),
page_ttest,confidential}.py`, `tests/test_m07_estimates.py`, `README.md` (layout, config, Module 7 files, 7.1
step 8, 7.2, 7.3, §8 E11–E13, §9).

## 2026-11-29 — Module 7: one workbook per crop, sheet names C_/S_/Comb_, CropWise_District_Area.csv, IA sheet, 7.4 as conf('P)

**Asked** (owner): 7.1 — workbook `<Crop_cd>_<Season_Nm>_<Crop_Nm>.xlsx`; sheet names ending `C_<Crop_Code>`
(C Central, S State, Comb both); `district_area.csv` → `CropWise_District_Area.csv` without SAMPLES, CROP_CD,
MERGE_CODE, MERGE_NAME, area saved / fetched on CROPCODE + DISTRICT only. 7.2 — the form saved as sheet "IA"
before the other sheets. 7.3 — T-test sheets after IA: Pooled, Central, State. 7.4 — screen and sheet exactly as
conf('P) of double-fold 02 State.xlsx (same formulas and layout), editable boxes after remark lines (2) and (3),
the sheet first in the workbook.

**Done**
- One workbook per crop: 7.1 writes into `paths.crop_workbook_file` (`estimate_workbook` removed from config /
  paths). `prepare.area_crop` (4-digit code, or `<CROP_CD>00` for several codes), `sheet_name` =
  `<page> <C|S|Comb>_<code>`, `sheet_order` = `info.SHEET_ORDER` (Confidential Sheet, IA, T-test Pooled / Central
  / State) then the 7.1 runs (C, S, Comb, code; Compiled Data → … → BD).
- `config.toml` `district_area = "CropWise_District_Area.csv"`; `store.AREA_COLUMNS` = CROPCODE, DISTRICT,
  DISTRICTNAME, AREA, UPDATED_ON; `area_sheet` / `save_area_sheet(…, cropcode, …)` keyed on CROPCODE + DISTRICT
  (codes as Excel text); merge codes start blank each run.
- 7.2: `IA_SHEET = "IA"`, the old "Information Accompanying" sheet is dropped on save.
- 7.4: `confidential.py` rewritten — `agency_row` / `finish` (the sheet's formulas: J = ROUND(√V·100/Y, 1) for
  Central, 2 for State / Pooled; Q, S differences; R, T stars from SIG_PREV / SIG_CES; U18 = U14 + U16 …; W),
  `layout` (Form B–W × rows 3–29 with the sheet's widths / heights, Hindi captions, number formats 0.00 / 0.0,
  editable REASONS / REMARKS boxes), `save` (remarks → All_Crops.csv `CONF_REASONS`, `CONF_REMARKS`; sheet first),
  `generate`. Page: FormSheet + *Save Confidential Sheet*. Cell styles gained `border: tb` and `fmt`.
- `excel._value` keeps "1." as text.

**Verification**: 34 tests pass (new `test_confidential_matches_workbook`: Central 5.0 / −2.38 / 20.16 * /
100.0, State 8.69 / 9.82 / 10.08 / 95.0, Pooled 4.36 / 1.27 / 16.94 * / 80 / 78 / 97.5 — the values of conf('P);
flow tests: workbook name, `C_0311` / `S_0300` sheet names and order, CropWise file columns and Excel-text codes,
area reused per CROPCODE + DISTRICT across samples, Comb sheet name, remarks saved and read back, workbook order
Confidential Sheet, IA, T-test Pooled / Central / State, then 7.1). Sandbox: 4 runs + 7.2 + 7.3 + 7.4 in the app,
Excel lists the sheets in that order; the Confidential Sheet exports as one page like conf('P).

**Files**: `config.toml`, `krishi_soft/core/{cells,paths}.py`, `krishi_soft/ui/form_grid.py`,
`krishi_soft/modules/m07_estimates/{prepare,store,info,confidential,page_confidential,excel}.py`,
`tests/test_m07_estimates.py`, `README.md` (layout, config, Module 7 files, 7.2, 7.3, 7.4, §8 E7, E8, E11, E12,
E14, E15, §9).

## 2026-11-29 — Module 7: area fetch, no ratio columns, short sheet names, T-test button, Confidential as conf('P)

**Asked** (owner): 7.1 — Area Sheet fetches area from `CropWise_District_Area.csv` on CROPCODE + DISTRICT; no
conversion factor / driage / recovery columns per row; sheets `Compiled (C_0311)`, `Intermediate (…)`, `%SE (…)`,
`Variance (…)`, `Area (…)`, `BD (…)`. 7.2 — *T-test* enabled when everything is already saved; disabled after an
edit until Save. 7.4 — sheet `Confidential`; font, size, layout, styling, scaling and Page Break View exactly as
conf('P); U25 "निदेशक" → "निदेशक / उप निदेशक".

**Done**
- Area fetch: the owner's real file had codes without leading zeros (`5`, `9`) and rows without CROPCODE —
  `store._area_file` now restores zeros (`crop4`, `pad(…, 2)`), blank areas are skipped, saved rows are
  normalised too.
- Area Sheet: `prepare.AREA_SHOWN` (no ratio columns) on screen and in the Excel sheet (ratios once in its header
  fields); `page_prepare._sheet` gives every district the ratio boxes' values (0 for merge dist code 1).
- `prepare.SHEET_SHORT`, `sheet_name` = `<short> (<C|S|Comb>_<code>)`, `SHEET_RE` / `sheet_order` for the new
  names; a run drops its sheets of the earlier names.
- 7.2: `IAData.saved` (IA_PLANNED in this year's row); `page_info._next_state` compares the boxes with the values
  last loaded / saved.
- 7.4: `SHEET = "Confidential"` (old "Confidential Sheet" dropped); layout at the sheet's own addresses (column A
  9.11, rows 1–2 empty, B3:W29), default row height 24, `Form.font_name` Mangal, `valign` top, `wrap` off, black
  `line_color`, style `weight` medium / thin, `Form.print_area`, `Form.page` → `excel._own_page_setup` (A4
  landscape, scale 90, margins 0 / header-footer 0.51", centred, Page Break Preview zoom 85); `_print_setup`
  leaves Page Break Preview sheets alone. The director line (U25 of the previous version = V27 of conf('P)) reads
  "निदेशक / उप निदेशक". FormSheet: font family per form, top anchoring, rows in points (`winfo_fpixels`).

**Verification**: 34 tests pass (new checks: Area sheet without ratio columns and with the ratios in its header;
area read from a file edited in Excel (311 / 1); `(C_0311)` names and order; `IAData.saved`; Confidential: name,
V27 text, Mangal 16 / bold / top, scale 90, landscape, A4, print area B3:W29, Page Break Preview 85, margins 0,
centred, medium / thin rules, column A 9.11, row 7 3.6). Sandbox in the app: area 100 fetched, T-test button
normal after load → disabled after an edit → normal when undone or saved; Excel exports Confidential as one page
at 90 % looking like conf('P).

**Files**: `krishi_soft/core/cells.py`, `krishi_soft/ui/form_grid.py`, `krishi_soft/modules/m07_estimates/{prepare,
page_prepare,store,info,page_info,confidential,excel}.py`, `tests/test_m07_estimates.py`, `README.md`.

## 2026-11-29 — Module 7.4: Save Estimate PDF

**Asked** (owner): after *Save Confidential Sheet*, enable *Save Estimate PDF*; it saves every sheet of
`<Crop_cd>_<Season_Nm>_<Crop_Nm>.xlsx`, first to last, into `<Crop_cd>_<Season_Nm>_<Crop_Nm>.pdf`.

**Decision**: the PDF is made by Microsoft Excel ("Save as PDF" of the whole workbook), so every sheet keeps its
own print set-up (Confidential at 90 % with its print area, the forms on one page, the tables fit to width) and
looks as printed from Excel. pywin32 is not installed and not in requirements, so Excel is driven through
PowerShell COM (`powershell -NoProfile -Command`, paths passed in environment variables, no window). Needs
Excel on the PC (it is used to check every sheet already); a clear message when Excel cannot start or the PDF is
open in a viewer.

**Done**: `krishi_soft/core/office.py` `excel_to_pdf(xlsx, pdf)` (temp file in the same folder, moved into place);
`config.toml` `crop_pdf`, `paths.crop_pdf_file`; `confidential.save_pdf(res)`; page: *Save Estimate PDF* button
next to *Save Confidential Sheet*, enabled only after a successful save, disabled again when a remark differs from
the saved text (enabled when changed back), and on a new crop / Generate.

**Verification**: 35 tests pass (new `test_estimate_pdf_has_every_sheet_in_order`, skipped without Excel: three
sheets → one PDF of three pages, no temp file left, missing workbook → FileNotFoundError). Sandbox in the app:
button disabled after Generate, enabled after Save, disabled after an edit and enabled when undone; the PDF has
the workbook's sheets in order (Confidential, IA, T-test Pooled / Central / State, then the 7.1 sheets), landscape.

**Files**: `krishi_soft/core/office.py` (new), `krishi_soft/core/paths.py`, `config.toml`,
`krishi_soft/modules/m07_estimates/{confidential,page_confidential}.py`, `tests/test_m07_estimates.py`,
`README.md` (stack, layout, config, Module 7 files, 7.4).

## 2026-11-29 — Claude Code sessions kept in the repository

**Asked** (owner): refer the Claude Code session from the project folder, so it can be resumed on other computers
after `git pull`.

**Decision**: Claude Code only reads sessions from `<user>/.claude/projects/<encoded project path>/` — it cannot be
pointed at the project folder (moving the whole config with `CLAUDE_CONFIG_DIR` would also move login
credentials into the repository). So: a project *Stop* hook saves the session into the repository after every
reply, and a restore command copies the saved sessions back into Claude Code's folder on another computer.
Stored gzip-compressed (this session: 36.6 MB → 17.8 MB) to stay under GitHub's 50 / 100 MB file limits.

**Done**: `tools/claude_sessions.py` (`save` from the hook's stdin `transcript_path`, `save-all`, `restore`,
`list`; standard library; atomic writes; the Claude folder name = project path with every non-letter/digit as
`-`, so it also works when the repository is cloned to another path); `.claude/settings.json` Stop hook
`python "$CLAUDE_PROJECT_DIR/tools/claude_sessions.py" save`; README §10.

**Verification**: hook command piped a Stop payload → `.claude-sessions/1a7846d8-….jsonl.gz` (17.8 MB),
decompressed content identical to the live transcript; `restore` into a temporary `CLAUDE_CONFIG_DIR` recreated
the 36.6 MB `.jsonl` in `projects/D--05-GIT-27-NSO-Agri-App/`; a second restore skips up-to-date files.
Not committed: the repository is public and a session holds the whole conversation — owner to decide.

## 2026-11-30 — Module 7 for cotton (whole module from 7.1, 2- / 4-picking, ratio vs regression)

**Asked** (owner): design and develop Module 7 for cotton. 7.1: a cotton crop code ticks all cotton codes and
hides the others (and the other way round); radio 2-picking / 4-picking and a Ginning Ratio box must be set
before Submit, which runs the complete Module 7; no district area. Input validated Sch20Block5p2 + Sch20RC7.
Reverse engineer `test-data/04_estimate/Cotton-4-picking/KH_4_Picking_Cotton_Estimate.xlsx` (4-picking; 2-picking
= the first 2 pickings as weight 1), regression and ratio method, the lower % S.E. wins. Tabs BD-Cotton_A,
BD-Cotton_B, Prev_year_details, Calculations, Information Accompanying, T-test, Confidential, saved in reverse
order into <Crop_cd>_<Season_Nm>_<Crop_Nm>.xlsx with the reference workbook's layout, fonts, sizes, formats and
scaling; Prev_year_details fetched from past estimates or typed, saved to the previous years with NEXT. Rows in
All_Est_Values.csv (SAMPLES 4 = Combined) and All_Crops.csv (SAMPLE_CODE 4, SAMPLE Combined).

**Reverse engineering**: the workbook (8 sheets, 24,120 formulas in `cal`) dumped cell by cell (values, formulas
and cached results, styles) and its formulas reduced to column patterns. `cal` = one row per plot (A rows 2-307,
B rows 308-757): weights, squares and products, counts, yield classes, m/l/r/nr flags, ancillary / condition /
reason flags; `Cotton` = the statistics (prototype reproduced all 21 cached values from the TN 2025-26 data:
the template's data is this season's cotton — 30 A and 80 B plots, na 26, nb 78). Found: B plots' ancillary flags
read two columns off (E16); T-test E/G too narrow (E17); E19/E20 check (E19); conf(p) fractions are text boxes.

**Decisions**: (1) the Excel sheets are written into a template made once from the reference workbook
(`tools/make_cotton_template.py` → `resources/cotton_estimate_template.xlsx`: `cal` and formulas removed, BD
sheets cut to their two style rows, renamed and ordered) so layout / fonts / formats / print set-up are the
original's; values computed in Python (Excel ROUND = `ttest.xround`), no formulas in the saved book. (2) The
screen draws each tab from the saved sheet (`core/sheet_form.py`: print area, merges, widths, heights, hidden
rows / columns, fonts incl. italic and colour, fills with theme colours and tint, the line of every side,
alignment, wrap, number formats, Excel-like text overflow) — what is shown is what is saved; `FormSheet` gained
per-cell font family / italic / per-side borders / vertical alignment / wrap / colour. (3) Crop code 12 (COTTON_A)
and name COTTON for the files (E18); statuses from the schedules (E20). (4) 7.2 – 7.4 do not list cotton.

**Files**: `krishi_soft/modules/m07_estimates/{cotton,cotton_book,page_cotton}.py` (new), `page_prepare.py`
(cotton bar, tick rules, Submit gating, cotton tabs), `page_common.py` (TickGrid show_only / set_enabled; cotton
left out of 7.2 – 7.4), `selection.py` (`is_cotton`, `cotton_ticks`, message), `krishi_soft/core/sheet_form.py`
(new), `krishi_soft/core/cells.py`, `krishi_soft/ui/form_grid.py`, `krishi_soft/ui/theme.py` (Card.TRadiobutton),
`krishi_soft/core/paths.py` + `config.toml` (`cotton_template`), `tools/make_cotton_template.py`,
`resources/cotton_estimate_template.xlsx`, `tests/test_m07_cotton.py`, `README.md` (layout, config, 7.1, Module 7
for cotton, §8 E16–E20, §9).

**Verification**: 39 tests pass (new: the reference workbook's BD data → every statistic of sheet Cotton and
the counts of info(p); composite factor 0.99 → ratio 5781 / %SE 5.22 vs regression 5635 / 5.33 → Ratio; tick
rules; whole flow on files: 32 plots incl. one lost, workbook name and sheet order, print set-up kept, BD rows
and print area, All_Est_Values / All_Crops rows, previous-year values saved and fetched back, 2-picking weights).
Sandbox in the app (TN 2025-26 KHARIF): tick rules and Submit gating; Submit → 7 tabs drawn like the reference
sheets; conversion factor typed on Prev_year_details → NEXT → lint 5781 kg/ha, ratio method, % S.E. 5.22;
Excel exports the 7 sheets in order (10 pages).

## 2026-11-30 — Double-click start on any PC and in any folder (launcher)

**Asked** (owner): the app must run whatever its folder and computer; on another PC or path it installs Python if
missing, creates the environment, installs the packages and starts — just by double-clicking, no manual work.

**Found**: the old shortcut held absolute paths to `.venv\Scripts\pythonw.exe`; a `.venv` does not survive a
move or copy (its pyvenv.cfg points at the base Python of the PC that made it); on this new PC the `.venv` had
no packages. Testing showed two more traps: a Python found on PATH can itself be another project's venv, and in a
deep folder pip fails on lxml's longest file (Windows' 260-character limit, off by default, admin to change);
deleting such a venv with PowerShell's Remove-Item fails the same way.

**Done**: `Krishi-Soft.cmd` (project root, double-click) → `tools/launch.ps1`: finds a real Python ≥ 3.11 with a
working tkinter (venvs skipped: `sys.prefix == sys.base_prefix`), else downloads Python 3.13.9 from python.org
and installs it per user, quietly (no admin, no PATH change); keeps the environment in
`%LOCALAPPDATA%\KrishiSoft\env-<SHA-256 id of the project folder>` (short path, outside the project); re-creates
it when missing / broken / for another folder or PC / requirements changed (marker `krishi_setup.txt`); the old
one is renamed first, then removed with `rd \?\…` (long paths); installs requirements.txt and checks the
libraries load; refreshes `Krishi-Soft.lnk`; starts `pythonw app.py`. Errors: message, `logs\launcher.log`,
"Press Enter". `tools/create_shortcut.ps1` now points shortcuts at `Krishi-Soft.cmd`. `.venv.old` git-ignored.
README §10.

**Verification**: copy of the project in a folder with spaces and parentheses → set-up 43 s, app window opens,
next start ~1 s; folder renamed → environment rebuilt; half-deleted environment → recovered; deep path → lxml
failed with an in-project `.venv` → fixed by the external environment (35 s), 37/39 tests pass there (the 2
others need test-data, not copied); python.org installer links (amd64, arm64) answer HTTP 200; the real project
folder: one double-click (37 s) → Krishi-Soft running. Not tested: the Python download/install branch itself
(this PC has Python) — the link and the installer options are the documented python.org ones.

## 2026-11-30 — Modules 1, 2, 3, 4, 6 additions and a UI that fits every screen

**Asked** (owner): M1 — *Open input folder* creates `Import_MasterList` when missing; two columns `VILL_NM`,
`VILL_LGD` at the end of the Master List CSV, filled by Module 2; apply the checks of `test-data/10_ML_checks`
during the import and save the errors in `Import_ML_errors.csv`. M2 — *Open input folder* creates
`Import_Schedules`. M3 — the tables shown by *Generate Control Register* / *Crop-Wise Control Register* were not
saved: save them as CSV in the *Open folder* folder. M4 — a `Crop_Cd - Crop_Nm` choice (none, one or several
crops) beside the Season dropdown. M6 — Season (radio), Sample (radio) and crops (tick boxes) before *Validate
Schedules*. UI — the window ran off the screen on other PCs; it must work alike on every screen size, Windows
scaling and version.

**Decided**: the Master List checks report but do not reject (F24 — Puducherry and every file without Hindi
columns would be refused); `VILL_NM` = `ORGVILL` else `SURVVILL` (F25); `VILL_LGD` only for a name found once in
the state + district (F26, Tamil Nadu 33 % — open question for the owner); M6 replaces only the selection's
results (F27); one scale factor + scrolling pages (F28, README §5.2).

**Done**:
- `ui/components.open_folder(path, create=True)` used by Home and Module 2.
- M1: `checks.py` (port of the owner's rules, all sheets of a file together, exact repeats once, a missing column
  one line); `service._check_file`, `_save_errors` → `<State>/Import_ML_errors.csv` (state + year lines replaced
  on re-import; unknown state → Master List root); `VILLAGE` columns at the end of `OUT_COLUMNS`, kept per UID and
  left out of the change signature; `reader._xlsx_raws` reads `.xlsx` with openpyxl as Excel shows the cells
  (number formats → leading zeros kept); `Sheet.columns` = header names (missing-column check).
- M2: `fill_villages(state, year)` after each import (report tab); `tools/make_lgd_villages.py` →
  `artifacts/a00_common_db/lgd_villages.csv.gz` (gzip, 4 MB, from the DGCES mapping); `paths.lgd_villages_file`.
- M3: `generate(state, year, view)` → `save_tables` / `view_table`: `Control_Register_<code>_<season>.csv`,
  `Crop_Wise_Control_Register_<code>_<season>.csv` (all seasons, Central + State in one file with `SAMPLE`);
  `paths.control_register_summary_file`; names under the tiles.
- M4: `crop_options`, `for_crops`, `generate(..., crops)`; file names `Central_NR_<codes>.csv`; page `TickGrid`.
- M6: `Selection`, `options`, `validate(state, year, sel)`, `ignore_errors(..., sel)`; page radios + tick boxes.
- `TickGrid` moved from `m07_estimates/page_common.py` to `ui/tickgrid.py` (shared; re-exported).
- UI: `ui/scaling.py` (factor = dpi/96 × fit to 1280 × 720 in the work area, ≥ 0.75; `tk scaling`; `px`, `pad`,
  `fit_geometry`; dpi awareness with the Windows 7 fallback; `KRISHI_SCALE`), `ui/scroll.py` (`FitScroll`,
  `install_wheel`; ScrollFrame and TickGrid answer `wheel_scroll` instead of `bind_all`); theme paddings, row
  height (font line + 8), radio indicator, banner drawing, page header, tables, home, main window through `px`;
  every module page, Home and the sidebar in a `FitScroll`; report window sized to the screen; module tables ask
  for fewer rows (they still grow with the window); narrow-table heading margin widened (headings were clipped).
- config.toml `[files]`: `ml_errors`, `lgd_villages`, `cr_ro`, `cr_crop`. README §2, §2.1, §5, §5.2, Modules 1–4
  and 6, §8 F24–F28, §9, §10.
- Tests: 47 (8 new: Master List rules, error file + village columns kept on re-import, village name / LGD fill,
  CR files per season, NR crops, M6 selection + other seasons kept, scale factor).

**Verification**: sandbox with all sample Master Lists (23 state error files; Tamil Nadu 28, Puducherry 60 lines),
village fill Tamil Nadu 1,879 names / 618 LGD codes; M3 files for Kharif and Rabi; M4 crops 03 + 12 → 3 rows;
M6 Kharif · Central · 03 → 79 checked, the full run's 1,731 validated rows and 287 failure lines kept.
Screenshots of Home and Modules 3, 4, 6, 7.1 at factor 0.85 (1024 × 600), 1.0 (1100 × 650) and 1.37 (150 % on
1920 × 1080): nothing cut off, scroll bars only where the page is larger than the window. Not tested on a second
physical PC / Windows 10.

## 2026-11-30 — One Season / Sample / Crop panel (Modules 6, 7.1 – 7.4); CR and NR file names

**What** (owner's request)
- M3: tiles renamed *Control Register (CR)* and *Crop-Wise CR*; each tile saves, for every season, one file per
  sample: `<Season Nm>_<Sample>_CR.csv` / `<Season Nm>_<Sample>_CropWise_CR.csv` (README §8 F29).
- M4: *Select All* / *Clear All* above the crop tick boxes; files always one per crop and sample
  (`Central_NR_03_JOWAR.csv`), whatever number of crops was ticked; no file for a list without rows (F30).
- M6: crop box titled *Crop(s)*, the "none ticked = all crops" line removed, *Select All* / *Clear All*; nothing
  selected when the page opens.
- 7.1 – 7.4: the Module 6 panel. 7.1 / 7.2: Sample as tick boxes; crops in their own box (7.1 4-digit codes, tick
  boxes; 7.2 2-digit crops); 7.3 / 7.4: Season and Crop only, crop as radio buttons. Nothing selected on arrival.

**Decisions** (F31)
- One widget, `ui/selection_panel.SelectionPanel` (cards side by side, as Module 6), built on `TickGrid`, which
  gained `single=True` (radio buttons, one choice), `bulk=True` (*Select All* ticked while all shown items are
  ticked, *Clear All* while none is; clicking ticks / clears them) and `min_width`.
- M6 requires at least one crop: with *Select All* present and nothing pre-selected, "nothing ticked = all crops"
  would be an invisible rule. `validate()` without a selection still checks everything (code / tests).
- 7.2 uses radio buttons for the crop (one): its form, ID and All_Crops.csv row are per 2-digit crop. The owner
  did not say radio for 7.2 explicitly — flagged in the report to the owner.
- The hand-over between sub-modules (*next* buttons) still pre-selects the previous page's choice; only a plain
  arrival starts empty. 7.1: leaving cotton unticks the samples cotton had ticked.
- M4 keeps "none ticked = all crops" (not asked to change) and its Season dropdown.
- NR crop key = `CROP_CD`, else derived from `CROPCODE`; file name adds `CROP_NM` when known. A crop in scope
  whose list is now empty has its same-day file removed, so the folder never shows stale NR.

**Files** `ui/selection_panel.py` (new), `ui/tickgrid.py`, `ui/theme.py` (tick image has a transparent gap so the
label does not touch the box), `m03_control_register/service.py` (`sample_tables`, `save_tables`; `view_table`
removed) + `page.py`, `m04_nr/service.py` (`_crop_label`, per-crop save, `NRResult.saved`) + `page.py` (buttons
stacked, folder / file count below the bar), `m06_validation/page.py`, `m07_estimates/page_common.py` (`Picker`
on the panel), `page_prepare.py` (area-sheet notes wrap, status wrap), `page_info.py`, `page_ttest.py`,
`page_confidential.py` (status line below the panel), `core/paths.py` (`control_register_summary_file(...,
sample)`, `central_nr_file` / `state_nr_file(..., crop)`; `_with_crops` removed), `config.toml` (`cr_ro`,
`cr_crop`, `central_nr`, `state_nr` patterns), README Modules 3, 4, 6, 7 / §2 / §2.1 / §8 F29 – F31 / §9 / §10,
tests (48: CR per sample, NR per crop + empty lists not saved, panel Select All / Clear All / one choice /
nothing selected).

**Verification**: sandbox (Tamil Nadu): M3 → `KHARIF_Central_CR.csv`, `KHARIF_State_CR.csv`, `RABI_…`; M4 crops
03 + 04 → 3 files (no empty State file); every page opens with nothing selected; 7.1 cotton tick → all cotton codes,
samples locked, *Clear All* → back; 7.1 Submit 0311 · State works; hand-over 7.2 → 7.3 pre-selects. Page widths at
1280 × 720 (100 %): all pages fit without a horizontal scroll bar; 1366 × 740 likewise.

## 2026-11-30 — Season panel in Modules 3 and 4; first season on arrival; 7.1 crop codes by 2-digit crop

**What** (owner's request)
- M3: Season as the Module 6 panel (radio buttons), first season selected on arrival.
- M4: the Module 6 panel — Season (first selected; *All seasons* kept as the last option so the all-season NR is
  still possible) + **Crop(s)** (title renamed, "none ticked = all crops" removed; *Select All* / *Clear All*).
- M6: first season and first sample selected on arrival.
- 7.1: first season on arrival; no *Select All* / *Clear All*; ticking a non-cotton 4-digit code keeps only the codes
  of the same 2-digit `CROP_CD` (none auto-ticked), unticking all restores every code. Point 4 of the request
  ("For Cotton Crop, ...") arrived incomplete — the existing cotton rule is kept (one cotton code ticks all cotton
  codes and hides the others) until the owner completes it.
- 7.2 – 7.4: first season on arrival; the page description starts with "Not for Cotton".

**Decisions** (README §8 F32)
- `SelectionPanel`: `crops=None` (Season-only, M3), `bulk=False` (7.1), `season_rows`, `select_first(sample=)`.
- M4 now requires at least one crop ticked, like M6 (without the hint, "nothing ticked = all crops" would be an
  invisible rule; *Select All* covers it). The service still treats no crops as all crops (code / tests).
- 7.1 rule in `selection.cotton_ticks` (pure function, tested); the 2-digit filter hides cotton codes as before.

**Files** `ui/selection_panel.py`, `m03_control_register/page.py`, `m04_nr/page.py`, `m06_validation/page.py`,
`m07_estimates/page_common.py`, `selection.py`, `page_prepare.py`, `page_info.py`, `page_ttest.py`,
`page_confidential.py`; tests `test_core.py` (select_first, Season-only and no-bulk panels), `test_m07_cotton.py`
(2-digit filter); README Modules 3, 4, 6, 7, §8 F32, §9.

**Verification**: 48 tests pass. In the sandbox app (Tamil Nadu) every page opens with season 1 · KHARIF selected
(M6 also Central); M3 Rabi click re-shows the tables; M4 refuses to run without a crop, *All seasons* lists 21
crops; 7.1 tick 0311 → only 0311, 0312 shown, nothing else ticked; untick → 18 codes; tick 1211 → all four cotton
codes, cotton mode. All pages fit 1280 × 720 at 100 % without a horizontal scroll bar.

## 2026-11-30 — Module 3 saves only the selected season

**What / why** (owner): *Control Register (CR)* and *Crop-Wise CR* saved the CSVs of every season; now only the
season selected on screen (`<Season Nm>_Central_…` and `<Season Nm>_State_…`). `CR_RC7.csv` stays all seasons
(Module 4 uses it). Switching the season afterwards only re-shows the tables; click a tile to save that season.
**Files** `m03_control_register/service.py` (`generate(..., season)`, `save_tables(..., season)`; None = every
season), `page.py` (passes the selected season), tests, README Module 3 + §8 F29.

## 2026-11-30 — Module 3: Harvest% column

**What / why** (owner): a `Harvest%` column = Harvested × 100 / Plan, 2 decimals, for every row (TOTAL included),
on screen and in the saved CR / Crop-Wise CR files, just after Harvested (owner's follow-up); written as
text (`91.72`, `50.00`) so the CSV keeps both decimals; blank when Plan is 0.
**Files** `m03_control_register/service.py` (`MEASURES`, `harvest_pct`, `_measures`), tests, README Module 3.

## 2026-11-30 — Module 1: Master List file renamed to ML_<Year>.csv

**What** (owner's request) The Module 1 output `artifacts/a01_MasterList_db/<State>/MasterList_<State>_<Year>.csv`
is now `artifacts/a01_MasterList_db/<State>/ML_<Year>.csv`, with every dependency changed.

**Decisions** (README §8 F33)
- The name lives only in `config.toml` (`[files] masterlist = "ML_{year}.csv"`); all code builds, lists and parses
  it through `core/paths.py` (`masterlist_file`, `masterlist_glob`, `masterlist_year_regex`), so no module code
  changed. The state still comes from the folder name; `{state}` stays supported in the pattern but is not used.
- The 22 Master Lists already imported in `artifacts/` (and the 22 of the scratch sandbox) were renamed to the new
  name so the Home tiles keep working without a re-import; another installation renames them or imports again.

**Files** `config.toml`, `core/paths.py` (docstring), tests `test_core.py` (expected path / regex),
`test_m01_master_list.py` (glob from `paths`); README §2 layout, §2.1, Module 1 output, Home tiles, §8 F33, §9.

**Verification**: 48 tests pass; with the real config `repo.masterlist_years()` = `['2025-26']`, 22 states with a
Master List, Tamil Nadu loads 1,980 rows from `Tamil Nadu/ML_2025-26.csv`.

## 2026-12-01 — Module 8: RC7 Preparation

**What** (owner's brief in `rough_prompt`, Module 8) Season panel (first season selected) + *Generate RC7*. Inputs
ML_<Year>.csv, the imported Sch20RC7.csv and the season's All_Est_Values.csv. Per crop of Sch20RC7: NEXP = Master
List rows of the crop, rcvd = Sch20RC7 rows, NEXNR = NEXP − rcvd, CONFAC = 10000 × driage (ginning for cotton) ×
conversion × recovery ratio; then the RC7 cleaning script
(`test-data/11_RC7_Cleaning_Script/01_RC_Cleaning_Script.py`).

**Design** (README Module 8, §8 F34)
- New package `m08_rc7/`: `cleaning.py` (the script's `clean_rc7`, rule for rule, globals as parameters),
  `service.py` (counts, CONFAC, per-sample cleaning, save), `page.py`; registry entry "8 RC7 Preparation"
  replaces the Aggregation placeholder.
- Counts per season + sample + crop; the crop after the script's merge (55 → 12, 57 → 56, 52 → 14), so cotton A + B
  get one NEXP.
- CONFAC from the row's estimate: same sample (or the Combined cotton row, SAMPLES 4), its crop code, else its
  2-digit crop; fewest samples, latest first. All_Est_Values.csv is read with every column (the Module 7 loader
  keeps only its own columns and dropped GINNING_RATIO). Blank conversion / recovery = 1; blank driage / ginning =
  CONFAC blank + warning.
- One file per sample (`[files] rc7_out = "{season}_{sample}_RC7.csv"`, `[artifacts] rc7 = "a08_RC7"`,
  `paths.rc7_dir / rc7_file`), RC7 layout without the app's CROPCODE / UID / TIMESTAMP.
- Port deviations: EXPTID stays text; columns the rules read are added blank when missing; integer "lost" columns
  are made float before blanking (pandas 3 refuses NaN in an int column; pandas 2 upcast silently).
- Open for the owner: the script's REJ rule sets every REJ to 0 (ported as written).

**UI** Season card · Generate RC7 · Open folder; status (saved files + warnings); tabs Crop summary, Central RC7,
State RC7 (fixed-size tab frames so the 61-column table scrolls inside the tab, not the page).

**Files** `config.toml`, `core/paths.py`, `modules/m08_rc7/{__init__,cleaning,service,page}.py`,
`modules/registry.py`, `modules/placeholder_page.py`; tests `tests/test_m08_rc7.py` (4); README §2, §2.1, layout,
Module 8, §8 F12 / F34, §9, §10.

**Verification**: 52 tests pass. The port equals the original script (run with exec) on all 1,887 Tamil Nadu
Sch20RC7 rows, seasons 1 and 4 × samples 1 and 2 (632 / 404 / 539 / 312 rows, no differing column). Sandbox app:
Kharif → KHARIF_Central_RC7.csv (631 rows), KHARIF_State_RC7.csv (398); JOWAR Central NEXP 80, received 79,
NEXNR 1, CONFAC 4000; cotton (12 + 55) NEXP 70, CONFAC 9900 from the Combined row (ginning 0.99); page fits
1280 × 720 and 1920 × 1080 without a page scroll bar.

## 2026-12-01 — Module 8: one RC7 file per season

**What** (owner) The screen stays as it is (Crop summary, Central RC7, State RC7 tabs); the saved output is now a
single `<Season_Name>_RC7.csv` (e.g. `KHARIF_RC7.csv`) holding the Central rows, then the State rows, instead of
`<Season>_Central_RC7.csv` + `<Season>_State_RC7.csv`.

**How** `config.toml` `rc7_out = "{season}_RC7.csv"`; `paths.rc7_file(state, year, season_name)` (no sample);
`service.generate` still cleans each ST separately (the script's rule) and saves `pd.concat` of the sample tables
in sample order; `RC7Result.saved` is one path. Page status: "saved KHARIF_RC7.csv (631 Central + 398 State rows)".

**Files** `config.toml`, `core/paths.py`, `m08_rc7/service.py`, `m08_rc7/page.py`, `tests/test_m08_rc7.py`; README
§2 layout, §2.1, Module 8 output, §8 F34, §9.

**Verification**: 52 tests pass (file name, Central rows before State rows). Sandbox app: Kharif →
`KHARIF_RC7.csv`, 1,029 rows (ST 1 × 631, then ST 2 × 398); tabs unchanged; page fits 1280 × 720. Two files of the
earlier per-sample format (`RABI_Central_RC7.csv`, `RABI_State_RC7.csv`) found in the real `artifacts/a08_RC7`
from an app run were left in place for the owner.

## 2026-12-01 — Module 8: EXPTID and SRL left out of the saved RC7

**What** (owner) `<Season_Name>_RC7.csv` is saved without the columns `EXPTID` and `SRL`; it now starts with `RC`.
The on-screen tabs keep both columns (the owner approved the screen as it is).

**How** `service.NOT_SAVED = ["EXPTID", "SRL"]`, dropped only when writing the file (`errors="ignore"`);
`RC7Result.tables` unchanged. Note: without EXPTID a saved row is identified by STAT, YR, SESON, ST, CROP, DIST,
VILL, EXPNO.

**Files** `m08_rc7/service.py`, `tests/test_m08_rc7.py`; README Module 8 output, §8 F34.

**Verification**: 52 tests pass (no EXPTID / SRL / UID / CROPCODE in the file, first column RC, EXPTID still in
the screen table). Sandbox: `KHARIF_RC7.csv` 1,029 rows × 59 columns, first columns RC, ST, YR, SESON, CROP, NEXP.

## 2026-12-01 — Module 8 Status Report: 8.1 RC7 Preparation, 8.2 Tables, 8.3 Annexures, 8.4 Charts

**What** (owner's brief) Module 8 becomes *Status Report* with four sub-modules. 8.1 = the former Module 8, saving
`artifacts/a08_Generated_RC7/<State>/<Year>/<Season_Name>/RC7.csv`. 8.2 Tables (RC7-Y1 … Y13, Tab 8 – 10, Table
Y-8(I) – Y-10(I)) and 8.3 Annexures (Annex-XIX … XXIV + the 5-year ICS / CES yields from Module 7) reverse-engineered
from the NSO report workbooks in `test-data/05_annexures/TAMILNADU(RB)-(D)Bilingual/`; 8.4 Charts = per crop the
5-year ICS (Pooled) vs CES yield trend, as `test-data/12_Charts/08 Charts - Color.docx`.

**Reverse engineering** The printed sheets copy `RC-7 Tables CYS-1 / CYS-2 / PYS-1 / PYS-2`, `7RC-7 TY-series` and
`RC-7 TAnnex`, which compute from the `RC-7` and `Crops` sheets of `CY / PY State Details & Capital-N` through
5,000-row helper sheets (Basicdata, yield, villages, Stdev, %se, cal) and ~45,000 table formulas built from 14
functions (COUNTIFS, SUMIFS, AVERAGEIFS, IF, AND, OR, SUM, ROUND, MAX, AVERAGE, STDEV, VAR, SQRT, FIXED, + CONCATENATE /
LEFT / RIGHT for labels). The RC-7 sheet has exactly RC7.csv's 59 columns (the reason EXPTID / SRL were dropped);
its YR is the start year (2024 for 2024-25) → 8.1 now writes YR 2025 for 2025-26 (F34).

**Design** (README Module 8, §8 F34 – F36)
- Evaluate the reference formulas instead of hand-porting ~45,000 cells: `core/xlcalc.py` (formula engine),
  `tools/make_status_report_model.py` (formulas → `resources/status_report_model.json.gz`, layouts →
  `status_tables_template.xlsx` / `status_annexures_template.xlsx`), `status_sheets.py` (the helper sheets with numpy,
  parameters read from each column's formula), `inputs.py` (State Details books from RC7.csv + Master List),
  `report.py` (fill the templates), `charts.py` (openpyxl line charts).
- Previous year = RC7.csv of the year before (run 8.1 for it); missing → empty columns + warning.
- Visible rows follow the data (empty crop / district slots hidden); hidden columns as in the reference.
- Annex-XXV: the yield table the brief calls "Annex-XXIV" is the reference's Annex-XXV(S1) layout; kept under that
  name so the reference Annex-XXIV (delegated persons) stays (F36, owner to confirm). Values from `All_Crops.csv` of
  the five years: Central / State / Pooled (Combined for cotton) yield and %SE, CES yield / %SE and ∆% (Pooled vs
  CES) in the crop's merged boxes.
- Package renamed `m08_rc7` → `m08_status_report` (rc7.py, rc7_cleaning.py, page_rc7.py, …); registry heading
  "8 Status Report" + 8.1 – 8.4; config `[artifacts] status_report = "a08_Generated_RC7"`, `[files] rc7_out =
  "RC7.csv"`, `tables_xlsx`, `annexures_xlsx`, `charts_xlsx`, `status_model`, `status_tables_template`,
  `status_annexures_template`.

**Files** `core/xlcalc.py`, `core/paths.py`, `config.toml`, `modules/m08_status_report/*`, `modules/registry.py`,
`tools/make_status_report_model.py`, `resources/status_*`, tests `test_xlcalc.py`, `test_m08_report.py`,
`test_m08_rc7.py`, `conftest.py` (resources copied); README §2, §2.1, Module 8, §8 F34 – F36, §9, §10.

**Verification**: 61 tests pass. Development check: the model fed with the reference CY / PY data equals Excel's
cached values on every RC-7 table (CY1 / PY1), TY table, TAnnex annexure, Tab 8 – 10 and Annex-XIX / XXI – XXIV;
1Tables S-1 differs only where its cache is stale (YEAR:0, counts one off from its own source CYS-1). Sandbox TN
Kharif 2025-26: Tables.xlsx 2.9 s, Annexures.xlsx 2.0 s; RC7-Y1 all crops 640 / 587 / 91.72 % (= Module 3); printed
through Excel: the reference layouts with the ten crops; Annex-XXV bilingual with the Module 7 yields; Charts.xlsx
charts as the reference (circles / triangles, values, legend, CES note). All pages fit 1280 × 720.

## 2026-12-01 — Owner round: Home tiles, processed import folders, 7.1 / 7.2 checks, Module 8 screens, no Module 9

**Request** (owner): Home state tiles 70 % in width and height with wrapped names and a font for the scaling /
screen; imported Master List and schedule files moved to a "processed" folder; 7.1 BD rows with REJ = 1 and Area
Sheet districts with fewer than 4 experiments in red; no estimate (7.1, 7.2) before every experiment is validated,
with a message; wide output in Module 2, 7.1, 7.2 scrolls inside its table instead of widening the window; no
"Developed by" text in any Module 8 Excel; 8.1 without EXPTID / SRL on screen and showing an existing RC7 on arrival;
8.2 – 8.4 with no output data on screen and their files with the reference fields; existing output loaded on arrival
/ selection with the option to generate again; Module 9 removed.

**Design** (README §5, §5.2, Modules 1 – 3, 7.1, 7.2, Module 8, §8 F12, F37 – F40, E21)
- Home: the tile grid is placed at 70 % × 70 % of its area (`TILE_AREA`); `fit_tile_font` picks the largest bold
  size (16 → 7 pt) at which every state name, word-wrapped, fits the tile; the `State.TButton` style gets that font,
  `wraplength` and centred text on every resize.
- `core/inbox.py`: `waiting()` (drop-folder files without `_Processed/` and Office lock files) and `move_processed()`
  (to `_Processed/<timestamp>/`, sub-folders kept, name clash → `_1`, locked file → warning). Module 1 moves every
  file it read; Module 2 a file whose (state, year) groups were all saved. `[folders] processed = "_Processed"`,
  `paths.processed_dir()`.
- `DataFrameTable` turns geometry propagation off and asks for min(column widths, 480 px) × its rows' height, so the
  Treeview no longer requests the sum of its columns; red rows through `set_df(red_when=…)` (kept when sorting).
  `GridTable.tint_row` for the Area Sheet. Module 2's "files waiting" label on its own wrapped line.
- `data.require_validated` raises `NotValidated` when a received schedule of the selection is not in the validated
  Sch20RC7; called by `prepare.prepare`, `info.load` and `cotton.plots`; `page_common.warn_not_validated` shows it.
- Module 8: `report.strip_credits` on every save + the tool leaves "Developed by" cells out of the templates
  (rebuilt); `Report.sheets` = sheet names only; pages 8.2 – 8.4 = Season card, Generate, *Open file*, *Open folder*,
  status (`components.open_file`); `rc7.load_saved` + 8.1 page shows it; `NOT_SAVED` columns dropped from the screen
  tables too. Module 3 `service.load_saved / saved_on` and the page shows saved tables until a tile is clicked.
- Checked the output fields cell by cell against the reference sheets (scratch `cmp_fields.py`): every text cell,
  merge, width, hidden column, print area, page set-up and header / footer equal; only data-driven rows differ.
- Module 9: registry line and `modules/placeholder_page.py` removed.

**Files** `krishi_soft/ui/home.py`, `ui/table.py`, `ui/form_grid.py`, `ui/components.py`, `core/inbox.py` (new),
`core/paths.py`, `config.toml`, `modules/registry.py`, `modules/placeholder_page.py` (deleted),
`m01_master_list/service.py`, `m02_import_schedules/service.py`, `m02_import_schedules/page.py`,
`m03_control_register/service.py`, `m03_control_register/page.py`, `m07_estimates/data.py`, `prepare.py`, `info.py`,
`cotton.py`, `page_common.py`, `page_prepare.py`, `page_info.py`, `m08_status_report/rc7.py`, `page_rc7.py`,
`report.py`, `page_reports.py`, `tools/make_status_report_model.py`, `resources/status_*`; tests `test_core.py`,
`test_m01_master_list.py`, `test_m03_to_m06.py`, `test_m07_estimates.py`, `test_m07_cotton.py` (fixtures: every
received schedule validated), `test_m08_rc7.py`, `test_m08_report.py`; README.

**Verification**: 65 tests pass. App at 1280 × 720 (sandbox TN 2025-26): Home tiles wrap "Jammu & Kashmir" and the
font grows with the window (9 pt at 1280 × 720, 16 pt at 1900 × 1000); Modules 2, 3, 7.2, 8.1 – 8.4 without a page
scroll bar (7.1 keeps a 4 px one from its crop selector); 7.1 BD red row; 7.1 Submit on 0311 refused with "9 received
schedule(s) of 0311 are not validated"; Module 3 and 8.1 – 8.4 show the saved results on arrival.

## 2026-12-01 — Module 8: Annex-XXV name and the REJ rule settled

**Decision** (owner): the ICS vs CES yield sheet is called **Annex-XXV**, template the reference "Annex-XXV" sheet;
the cleaning script's REJ rule is meant to set REJ to 0 on every row.

**Design** Both match what was built — no code change. The reference books with a sheet named exactly *Annex-XXV*
are English-only (`1Annexures.xlsx`: typed Puducherry 2015-16 values; `1Annexures(Eng).xlsx` / `- P`: linked to a
*Common* sheet); the bilingual `1Annexures(Bi).xlsx` (source of Annex-XIX … XXIV) has the same table, same columns
and blocks, as *Annex-XXV(S1)*, which remains the template of the output sheet *Annex-XXV*. README §8 F34 and F36 no
longer open questions.

**Files** README §8 (F34, F36).

## 2026-12-01 — Home: state tiles aligned top left

**Request** (owner): "all the state name tiles should be aligned to the top and left of the window".
**Design** The 70 % tile grid is placed at the top left of its area (`place(anchor="nw")`, pulled back by the tiles'
own gap so the first tile lines up with the *Select a State* heading and the cards above) instead of centred; size,
wrapping and font fitting unchanged.
**Files** `krishi_soft/ui/home.py`; README §5 Home.

## 2026-12-02 — Module 1: DIST_LGD (district LGD code) in the Master List

**Request** (owner): a new Master List column `DIST_LGD`, looked up on STATE + DISTRICT in sheet *Final* of
`test-data/09_From_Karan/LGD Codes/LGD_Sheet(F).xlsx` (`DISTRICT_LGD`), stored in
`artifacts/a00_common_db/district_info.csv` for later use and imported from that CSV; the last three columns
`DIST_LGD, VILL_LGD, VILL_NM`.

**Design** (README Module 1, §4.4, §8 F41)
- `tools/add_district_lgd.py` (one-off, re-runnable): reads the sheet (read only), keys padded to 2 digits, a key
  repeated with different codes is skipped and listed (the sheet's 4 repeats agree), then
  `lookups.set_district_lgd()` writes the `DIST_LGD` column into district_info.csv (appended after the owner's
  columns; other values untouched). Run on this installation: 623 of 624 districts filled; 33/30 KANYAKUMARI is not in
  the sheet (blank).
- `lookups.district_lgd()` reads the codes back; `DISTRICT_INFO_COLUMNS` gains `DIST_LGD` (blank for districts that
  Module 1 adds later).
- Module 1 `_save`: `DIST_LGD` for every row of the saved Master List (new and old rows); not part of the change
  signature, so it does not renew TIMESTAMP; column order `… TIMESTAMP, DIST_LGD, VILL_LGD, VILL_NM`; a WARNING per
  state lists districts without a code.

**Files** `krishi_soft/core/lookups.py`, `modules/m01_master_list/service.py`, `tools/add_district_lgd.py` (new),
`artifacts/a00_common_db/district_info.csv` (DIST_LGD column), tests `test_m01_master_list.py`; README.

**Verification**: 66 tests pass (new: codes written by the tool from a small Final sheet, imported into the Master
List, new district blank + warning, column order). Real district_info.csv: same 624 rows and values, plus DIST_LGD.
The installation's Master Lists get the column at the next *Import Master List* (their source files are still in
`Import_MasterList/`).

## 2026-12-02 — district_info.csv: state / RO / SRO / district columns from the Master Lists

**Request** (owner): `district_info.csv` with the columns `STATE, STATE_SHORT, STATE_NM, STATE_HNM, RO, RO_NM,
RO_HNM, SRO, SRO_NM, SRO_HNM, DIST, DIST_NM, DIST_HNM` mapped from the Master List columns `STATE, SHORTSTATE,
STATENAME, HSTATENAME, ROCODE, RONAME, HRONAME, SROCODE, SRONAME, HSRONAME, DISTRICT, DISTRICTNAME, HDISTRICTNAME` of
the Excel files in `Import_MasterList` and its sub-folders; then `DIST_LGD` from sheet *Final* of `LGD_Sheet(F).xlsx`
(STATE + DISTRICT → DISTRICT_LGD); all dependent code on the new column names.

**Design** (README §4.4, Module 1 step 5, §8 F42)
- `lookups.DISTRICT_INFO_FROM_ML` holds the mapping; `DISTRICT_INFO_COLUMNS` = its keys + `DIST_LGD`; key
  `DISTRICT_KEY = STATE + DIST`.
- `lookups.district_rows(master list rows)`: one row per STATE + DIST, each value the most used one (case/space
  variants count as one), chosen per level — state columns over the state, RO / SRO names over every row of the RO /
  SRO code, codes and district names over the district — so an office is spelt one way; returns the values seen spelt
  differently.
- `tools/make_district_info.py` (re-runnable): reads every Master List workbook below `Import_MasterList`
  (`_Processed/` included; STATE from EXPTID when missing), writes the file, keeps districts no Master List has and
  DIST_LGD typed for districts the LGD sheet lacks (reads the earlier layout too), then runs
  `tools/add_district_lgd.py`. Run here: 41 files, 624 districts (same keys as before), DIST_LGD 623 (33/30 KANYAKUMARI
  blank, unchanged), 89 spelling differences listed; 10 DIST_NM differ from the earlier file (most used over all
  files now). Codes that disagree: districts 03/06, 03/20, 29/23, 29/25 in two SROs; SRO 1810 named GUWAHATI and
  SILCHAR.
- Module 1: `add_missing_districts(rows)` appends new districts with all columns from the import (no longer the state
  name from state_info.csv); warning per differing value of a new district; `district_lgd` / `set_district_lgd` on
  STATE + DIST. A file of the earlier layout (no DIST column) is never guessed at: Module 1 reports an ERROR and leaves
  it, `set_district_lgd` raises — rebuild with the tool. No other module reads district_info.csv.

**Files** `krishi_soft/core/lookups.py`, `modules/m01_master_list/service.py`, `tools/make_district_info.py` (new),
`tools/add_district_lgd.py` (docstring), `artifacts/a00_common_db/district_info.csv` (rebuilt), tests
`test_m01_master_list.py`; README.

**Verification**: 67 tests pass (new: earlier layout left untouched with an error; tool builds from a drop folder and
`_Processed/`, STATE from EXPTID, RO name chosen per RO, old-only district and typed code kept, LGD filled; Module 1
then imports DIST_LGD). Real file compared with the previous one: same 624 keys, identical DIST_LGD, no blank value
except KANYAKUMARI's code.

## 2026-12-02 — Module 1: district columns checked against district_info.csv; DIST_LGD from the file

**Request** (owner): while importing a Master List, (1) a row without `DIST_LGD` gets it from district_info.csv
(STATE + DISTRICT); (2) a row with `DIST_LGD` or STATE + DISTRICT must match `SHORTSTATE, STATENAME, HSTATENAME,
ROCODE, RONAME, HRONAME, SROCODE, SRONAME, HSRONAME, DISTRICTNAME, HDISTRICTNAME` of district_info.csv; on any
mismatch the row is not imported and the error goes to Import_ML_errors.csv.

**Design** (README Module 1 steps 2 and 5, §4.4, §8 F43)
- `reader.ALIASES`: an optional `DIST_LGD` column (`DISTRICT_LGD`, `DISTLGD`, `DISTRICTLGD`) is read.
- `service.district_mismatches(rows, info)`: the district is found by the row's DIST_LGD when exactly one district has
  that code (STATE and DISTRICT then compared too), else by STATE + DISTRICT (the row's DIST_LGD then compared with
  the district's, when both exist). Names via the new `codes.name_key` (NFC, invisible characters dropped, no spaces,
  upper case), codes ignoring leading zeros; blank cells not compared. `_check_district_values` runs after
  district_info.csv got this import's new districts, leaves the rows out, one ERROR per differing cell (FILE, SHEET,
  ROW, COLUMN, VALUE, STATE, YEAR) and a count message.
- `_save`: DIST_LGD = district_info's code, else the row's own; `_report_missing_dist_lgd` skips rows with their own.
- `lookups.load_district_info()` (also used by `district_lgd`); `_spellings` groups by `name_key` and writes the
  chosen spelling with single spaces (a name with a line break inside, CHHOTA UDEPUR, no longer wins). district_info.csv
  rebuilt: same values except that name's form; 84 spelling differences listed (was 89 — 5 Hindi pairs differed only
  invisibly).
- Effect measured on the 41 workbooks (not imported — the real Master Lists and files are untouched): 3,576 of
  88,476 rows would be left out (4 %; Karnataka 1,634 of 4,838; Rajasthan 670; UP 584) — mostly older / newer names
  in some files (BANGALORE / BENGALURU, GULBARGA / KALABURGI, FAIZABAD / AYODHYA, GANGANAGAR / SRI GANGANAGAR) and
  Punjab districts 03/06, 03/20 under another SRO.

**Files** `krishi_soft/core/codes.py`, `core/lookups.py`, `modules/m01_master_list/reader.py`, `service.py`,
`checks.py` (docstring), `artifacts/a00_common_db/district_info.csv`; tests `test_m01_master_list.py`; README.

**Verification**: 69 tests pass (new: `name_key`; a sheet with case/space variants imported, RONAME / SROCODE
differences, a DIST_LGD of another district, a DIST_LGD other than the district's left out with their
Import_ML_errors.csv lines; DIST_LGD fetched, own DIST_LGD kept where district_info.csv has none).

## 2026-12-02 — Module 1 redefined: Master List (1.1 Import, 1.2 Edit Districts, 1.3 Edit Crops)

**Request** (owner): Module 1 "Master List", opening sub-module 1.1; 1.1 = the working Module 1 moved there; 1.2 Edit
Districts and 1.3 Edit Crops: State code dropdown → Submit (enabled after a pick) → the state's rows of
district_info.csv / crop_info.csv; add a row or edit one (1.2: RO, RO_NM, RO_HNM, SRO, SRO_NM, SRO_HNM, DIST_NM,
DIST_HNM; 1.3: SEASON, CROPCODE, CROPNAME, CROP_CD, CROP_NM, MAX_WEIGHT, DRIAGE_RATIO, RECOVERY_RATIO,
CONVERSION_FACTOR); Save enabled only with no blank field (1.2) / CROPCODE filled (1.3); on Save a row repeating
DIST_LGD or STATE + DISTRICT (1.2), STATE + SEASON + CROPCODE + CROPNAME + CROP_CD + CROP_NM (1.3) anywhere in the
file is an on-screen error, else the row is saved with a timestamp.

**Design** (README §3 point 4, §5, Module 1, §8 F44)
- Registry: heading `1 Master List` + `1.1 Import Master List` (`page_import.py`: tile, Open input folder, files
  waiting, the run report on the page — the Home card and `components.report_dialog` removed),
  `1.2 Edit Districts`, `1.3 Edit Crops` (`page_edit.py`, one base page). `ModuleSpec.needs_state`: Module 1 and 2
  work without a State; Home's new *Master List* tile opens the workspace at Module 1 (`MainWindow.open_module`), so a
  first import is possible before any state tile is active; the other modules' buttons are disabled while no State is
  chosen (theme: dimmed).
- `edit_info.py` (no tkinter): rows of a state with their file position (`_ROW`, hidden), `new_district` /
  `new_crop`, `district_blanks` / `crop_blanks` (drive the Save button), `save_district` / `save_crop`: numbers
  checked, duplicates over the whole file except the row itself, the row must still be where it was shown, written in
  place / appended with `TIMESTAMP`; other rows and the file's own columns kept. Editable beyond the list: DIST and
  DIST_LGD for a new row (they are the keys checked), DIST_LGD for a row without one (KANYAKUMARI, else never
  savable), state columns for a state with no row.
- `lookups.INFO_TIMESTAMP`; `set_district_lgd` keeps the code of a row with a TIMESTAMP; `make_district_info.py` keeps
  such rows as they are (screen edits are not lost on a rebuild); `check_district_info` public.
- Theme: read-only entries shaded.

**Found** 4 rows of district_info.csv share a DIST_LGD (Uttarakhand 05/01 + 05/15 UTTARKASHI 57, 05/11 + 05/14
NAINITAL plains / hills 51) — under the duplicate rule they cannot be saved; left for the owner.

**Files** `krishi_soft/modules/registry.py`, `modules/m01_master_list/edit_info.py` (new), `page_edit.py` (new),
`page_import.py` (new), `checks.py` (docstring), `ui/home.py`, `ui/main_window.py`, `ui/components.py`, `ui/theme.py`,
`core/lookups.py`, `tools/make_district_info.py`; tests `test_m01_edit_info.py` (new), `test_m01_master_list.py`;
README.

**Verification**: 76 tests pass (registry; district edit, blanks, duplicates on DIST_LGD and STATE + DIST across
states, non-numbers, new row, moved row; crop edit, numbers, duplicates with '01' = '1' and case, new row, value read
by the app; state list; rebuild keeps a screen-edited row). Screenshots at 1400 x 900 on the real files (no write —
checked by checksum): Home tile, workspace without a State (modules 3–8 dimmed), 1.2 Uttarakhand rows / a picked
row / a new row refused for DIST 01 and DIST_LGD 57, 1.3 Tamil Nadu crops with Save disabled for a blank CROPCODE.

## 2026-12-03 — Module 1 back on the Home page: three boxes (Import Master List, Edit Districts, Edit Crops)

**Request** (owner): bring 1.2 and 1.3 to the Home page, right of the "Import Master List" box; make that box smaller
and put two boxes side by side for 1.2 and 1.3; after selecting a state, no Module 1 — the UI as before.

**Design** (README §3 point 4, §5, Module 1, §8 F45)
- Home: right of the Year card a frame with three cards in grid columns of equal weight (`home._box`: title row,
  text wrapped at a fixed width, button row at the bottom). *Import Master List* = the earlier import (background
  task + `report_dialog`), *Open input folder* beside its title so the three boxes stay the same height; *Edit
  Districts* / *Edit Crops* open `page_edit.open_editor(home, DistrictsPage / CropsPage)`: a Toplevel with a scrolling
  holder and the editor page, one per editor (raised and its state list re-read on a second click).
- First try used equal-width (`uniform`) columns: every box took the import box's width and the page outgrew a
  1100 px window; now the boxes ask only for their contents (text wrap 185 design px) and share the rest.
- Restored to as before 2026-12-02 F44: `registry.py` (Module 2 first, no Module 1, no `needs_state`),
  `main_window.py` (no nav disabling, no `open_module`), `components.py` (`report_dialog`), the nav-button theme;
  `m01_master_list/page_import.py` removed. Kept: `edit_info.py`, `page_edit.py`, read-only entry shading.

**Files** `krishi_soft/ui/home.py`, `modules/m01_master_list/page_edit.py`, `modules/registry.py`,
`ui/main_window.py`, `ui/components.py`, `ui/theme.py`; tests `test_m01_edit_info.py`; README.

**Verification**: 76 tests pass. Screenshots on the real files (read only): Home at 1400 x 900 and 1100 x 760 (no
horizontal scroll), the Edit Districts window with Tamil Nadu's rows and a picked row, the same window returned on a
second click, the workspace after a state tile starting at Module 2.

## 2026-12-03 — Home boxes without descriptions, sized to content; Season dropdown in 1.3 Edit Crops

**Request** (owner): remove the description text from the Import Master List, Edit Districts and Edit Crops boxes;
every box only as wide as its content, no extra space; in 1.3 a Season dropdown to pick before Submit.

**Design** (README §5 Home, Module 1.3, §8 F46)
- `home._box(top, title)`: a card packed left in the top row (no expand, `fill="y"`), its title, its buttons at the
  bottom. The width is the larger of the title and the buttons; the free space stays right of the last box. *Open
  input folder* moved beside the *Import Master List* tile (the title row then needs no button).
- 1.3: `CropsPage.add_filters` adds *Season* between State code and Submit. Picking a state fills it from
  `edit_info.season_choices(state)` (crop_info.csv seasons ∪ the state's Master List SEASONCODEs, SEASONNAME of the
  newest year; one season is chosen by itself); Submit needs both. `crop_rows(state, season)` filters (leading
  zeros ignored), *Add new row* fills SEASON. The base page got the hooks `add_filters`, `_state_picked`,
  `heading_text`; 1.2 is unchanged.

**Files** `krishi_soft/ui/home.py`, `modules/m01_master_list/page_edit.py`, `modules/m01_master_list/edit_info.py`;
tests `test_m01_edit_info.py` (`test_crops_by_season`); README.

**Verification**: 77 tests pass. Screenshots on the real files (read only, checksums unchanged): Home at 1100 x 760
and 1400 x 900 (boxes tight, no scroll bar); Edit Crops, Tamil Nadu → seasons `1 — KHARIF`, `4 — RABI`, Submit
disabled until a season is picked, SEASON 4 → 18 rows, a new row prefilled with SEASON 4.

## 2026-12-04 — Glass / pastel theme, Home cards, deletes, done crops not offered again (F47)

**Request** (owner): glossy / glass theme on an agricultural pastel palette for the whole app; no description text
on any page; above the state tiles the cards *x/y states with ML* and *z experiments*; on Home delete the Master
List of one or several states for the chosen year; delete one or several rows in 1.2 / 1.3; Module 2 shows the
schedules already imported on arrival; Module 3 does not show its saved register on arrival; Module 5 *View
Schedule* always fully visible; Module 6 does not offer again a crop validated for a season + sample until its
inputs change; 7.1 – 7.4 lock a crop whose output is there until their inputs (validated data / 7.1 output / 7.3
output) change; *Open Estimates Folder* always enabled, creating the folder.

**Design** (README §5, §5.1, Modules 1.2, 1.3, 2, 3, 5, 6, 7; §8 F47)
- Theme: new pastel palette `P`; rounded images built pixel by pixel (`theme._rounded`, anti-aliased, 9-slice
  ttk image elements, no image files): frosted glass cards with sheen and soft shadow (`Glass.card`), glossy
  buttons `Gloss.leaf / glass / wheat / clay / tile` with hover, pressed and disabled images; the sidebar items
  keep clam's flat layout; pastel banner with a glass title panel on Home. `ModulePage` shows the title only.
- Home: stat cards from `m01.service.masterlist_counts(year)` (y = state_info rows, x = states with
  `ML_<year>.csv`, z = rows of every Master List of all years); *Delete Master List…* → `page_delete.DeleteMasterListDialog`
  (tick boxes, confirmation) → `service.delete_master_lists(states, year)` (only the ML files; empty folder removed).
- 1.2 / 1.3: multi-row selection, *Delete selected rows* → `edit_info.delete_districts / delete_crops` (refused
  when a row moved since shown); the form is cleared while several rows are selected.
- Module 2: `service.imported_schedules`, `last_import`; table under the report, reloaded on arrival / after import.
  Module 3: no `load_saved` on arrival (service kept). Module 5: `FitScroll.footer_frame` + `ModulePage.footer()`,
  a bar under the scrolled area holding *View Schedule*.
- Done crops: `core/done_log.py` (`signature` = MD5 of the input rows, write-time columns dropped, sorted;
  `record / forget / done`, output file + sheet names checked through `xl/workbook.xml`), `done_log.csv`
  (`[files] done_log`, `paths.validation_done_file`, `estimates_done_file`). Module 6 records crops whose
  schedules all passed and hides them (note lists them); `m07_estimates/done.py` gives each step its fingerprint
  and keys (7.1 season + samples + code; 7.2 season + samples + CROP_CD; 7.3 / 7.4 season + CROP_CD); `TickGrid.set_locked`
  greys locked crops with *✓ done*; Submit refuses a locked crop still ticked; cotton not locked.
- `page_common.open_estimates_folder` creates the season (or year) folder and opens it; button always enabled.

**Files** `krishi_soft/ui/theme.py`, `ui/home.py`, `ui/main_window.py`, `ui/page_base.py`, `ui/scroll.py`,
`ui/tickgrid.py`, `core/done_log.py` (new), `core/paths.py`, `config.toml`, `modules/m01_master_list/service.py`,
`edit_info.py`, `page_edit.py`, `page_delete.py` (new), `m02_import_schedules/service.py`, `page.py`,
`m03_control_register/page.py`, `m05_view_edit/page.py`, `m06_validation/service.py`, `page.py`,
`m07_estimates/done.py` (new), `prepare.py`, `info.py`, `ttest.py`, `confidential.py`, `page_common.py`,
`page_prepare.py`, `page_info.py`, `page_ttest.py`, `page_confidential.py`; tests `test_done_log.py` (new),
`test_m01_edit_info.py`, `test_m02_import_schedules.py`, `test_m03_to_m06.py`, `test_m07_estimates.py`; README.

**Verification**: 84 tests pass. Screenshots on the real files (read only; no file under `artifacts/` written by
the runs) at 100 %, 125 % and 150 % scaling: Home (stat cards 22/22 and 37,695), the delete dialog, the Edit
Districts window with two rows selected, Modules 2, 3, 5 (button inside a 1100 × 700 window at every scale), 6,
7.1 – 7.4. TickGrid locking checked in a Tk window (locked untickable, ticked-locked can be unticked, Select All
skips locked).

## 2026-12-04 — Glossy theme made quick (F48)

**Request** (owner): check whether the glossy / glass theme made the app laggy; replace it with a glossy theme that
responds quickly, or else go back to the simple theme.

**Finding** (`bench.py` in the session scratchpad: start-up, Home / Module 6 / 7.1 window resizes, page switches,
full repaint; real files, read only; 1400 × 900, scale 1.0): the F47 theme was far slower than the simple theme it
replaced — start-up 6.2 s vs 1.2 s, Home resize 9.6 s vs 0.24 s, Module 6 resize 5.7 s vs 0.31 s, page switch
241 ms vs 26 ms. Cause: a ttk image element stretches by repeating its middle slice (`Ttk_Fill` tiles it); the gloss
images had a 2–4 px middle, so every card / tile repaint made thousands of draws of a photo image with
transparency. The images were also built pixel by pixel in Python.

**Design** (README §5.1, §8 F48): same look and palette; `theme._rounded(root, side, top, bottom, radius, …)` makes
an image whose gloss band and rounded rim lie in the fixed borders and whose middle is one flat `MIDDLE = 256` px
block — a widget is painted with a handful of draws. Rows are filled with one `put` per run of pixels (only the
rounded sides per pixel). The elements get `width` / `height` = their borders, so the large image does not become
the widgets' minimum size. Gloss band = top border (`px(12)`).

**Result**: start-up 1.25 s (simple 1.12 s), page switch 26 ms (25), full repaint 91 ms (87), resizes 0.31–0.36 s
(0.24–0.32 s); at 150 % equal to the simple theme within noise. Screenshots unchanged in look; Module 5 button
still visible.

**Files** `krishi_soft/ui/theme.py`; README; DESIGN_HISTORY.

## 2026-12-04 — Validate Schedules becomes sub-module 6.1 of Crop Estimates; modules renumbered (F49)

**Request** (owner): move *Validate Schedules* completely to the first sub-module of *Crop Estimates*, number the
modules and sub-modules after it accordingly, and change the code to match.

**Design** (README §2, §3, §5, Module 6, Module 7, §8 F49, §9)
- Workspace (`registry.py`): 2 – 5 unchanged; **6 Crop Estimates** = 6.1 Validate Schedules, 6.2 Prepare
  Estimate, 6.3 Information Accompanying, 6.4 T-test, 6.5 Confidential Sheet; **7 Status Report** = 7.1 RC7
  Preparation, 7.2 Tables, 7.3 Annexures, 7.4 Charts. Clicking 6 opens 6.1.
- Code: the validation package joined the Crop Estimates package — `m06_validation/service.py` →
  `m06_estimates/validation.py`, `rules.py` → `validation_rules.py`, `page.py` → `page_validation.py`;
  `m07_estimates/` → `m06_estimates/`, `m08_status_report/` → `m07_status_report/`; tests renamed
  `test_m06_cotton.py`, `test_m06_estimates.py`, `test_m07_rc7.py`, `test_m07_report.py`.
- Numbers in page titles, messages, docstrings, comments, `config.toml` comments, `show_module` targets, the
  `done_log.csv` step keys (`6.1` – `6.5`; no done log existed yet in this installation) and the `SOURCE` labels
  written to `All_Crops.csv` were renumbered in one pass (7.1 – 7.4 → 6.2 – 6.5, 8.x → 7.x, Module 6 → 6.1,
  7 → 6, 8 → 7). The pass also hit three number values (column widths `8.4` in `ttest_sheets.py`, a `7.4` % S.E.
  in a test); found by replaying it on the committed files and restored.
- Kept: the artifact folders `a06_validation`, `a07_Estimates`, `a08_Generated_RC7` (existing data stays where it
  is); README §8 rows keep the numbers of their time (note added above the table).

**Files** `krishi_soft/modules/registry.py`, the moved / renamed packages and every module referring to them,
`krishi_soft/core/paths.py`, `core/done_log.py`, `ui/*` comments, `config.toml`, `tools/make_status_report_model.py`,
`tools/make_cotton_template.py`; tests (renamed files, `test_core.test_validation_is_the_first_crop_estimates_sub_module`);
README.

**Verification**: 85 tests pass. Screenshots on the real files (read only): left pane 6 Crop Estimates (6.1 – 6.5)
and 7 Status Report (7.1 – 7.4), clicking 6 opens *Module 6.1 — Validate Schedules*, 6.2, 6.5, 7.1, 7.4 open.

## 2026-12-04 — Output folders renamed after the module numbers; files moved (F50)

**Request** (owner): rename the output folders and move the files accordingly (asked: file names stay as they
are; folders named after the sub-module numbers).

**Design** (README §2, §2.1, Modules 6.1, 6, 7, §8 F50)
- `config.toml [artifacts]`: `validation = "a06_1_Validation"`, `estimates = "a06_2_Estimates"`,
  `status_report = "a07_Status_Report"`. New `[artifacts_renamed]` (earlier name → key) read by `config.Settings.renamed`.
- `core/paths.migrate_renamed_folders()`, called by `app.py` at start-up (messages to the log): renames a folder of
  an earlier name to the current one; an empty current folder is replaced; when Windows refuses the folder rename
  (here: "Access is denied" — a program held a handle in the folder, though neither the app nor Excel ran) the
  files are moved one by one (`_move_contents`) and the emptied old folders removed; files in use or two filled
  folders give a warning and nothing is overwritten. Other installations (the repo is public) are migrated the same
  way on their next start.
- Comments / docstrings naming the folders updated (`paths.py`, `data.py`, `store.py`, `rc7.py`).

**Data moved** (this installation): `a06_validation` 17 files → `a06_1_Validation` (folder renamed);
`a07_Estimates` 14 files → `a06_2_Estimates` and `a08_Generated_RC7` 4 files → `a07_Status_Report` (file by file,
after the folder rename was refused); byte totals equal before and after; old folders removed. `a08_RC7/` (layout
before 2026-12-01, not used by the app) left untouched.

**Files** `config.toml`, `krishi_soft/config.py`, `krishi_soft/core/paths.py`, `app.py`, comments in
`m06_estimates/data.py`, `store.py`, `m07_status_report/rc7.py`; tests `test_core.py`
(`test_renamed_output_folders_are_moved_once`, `test_renamed_folder_moved_file_by_file_when_windows_refuses`);
README.

**Verification**: 87 tests pass; app pages open on the moved data (screenshots, read only).

## 2026-12-04 — 7.4 Charts: 5-year yields typed on the screen, saved for Modules 6 and 7 (F51)

**Request** (owner): in Charts a crop without data got no chart. Provide on the screen the entry of the 5-year yield
estimates for every 2-digit crop code of the Master List; after entry, make the charts; save the 5-year yields in the
corresponding CSV files so Estimate Preparation and Status Report pick them up next time.

**Design** (README Module 7.4, 6.5, §8 F51, §9)
- `m07_status_report/yields.py` (no tkinter): `load` → `YieldTable` (crops of the season from `inputs.context`, as
  Annex-XXV; years oldest first; ICS = YIELD(PCT_SE) of the Pooled row, Combined for cotton; CES = `store.ces_of`;
  ICS locked when computed — YIELD present and SOURCE not *entered in …*); `check` (typed text parsed with
  6.3's `info.parse_with_se`: 1000, 1000(5.20), NA; every unreadable value listed, nothing saved; only changes
  returned; locked ICS ignored); `save` (as 6.3 saves typed years: ICS → YIELD, PCT_SE, VARIANCE, SE with SOURCE
  *entered in 7.4*; CES → CES_yield / CES_%SE of every estimate row of the crop; `store.update_crop_rows` into
  All_Crops.csv of that year).
- Storage = each year's `All_Crops.csv` because 6.3 (five-year table), 6.4 (previous year, `latest_ces`), 6.5 and
  7.3 (`report.yield_rows`) already read the 5-year yields there — nothing new to wire up.
- `charts.trends_of` builds the trends from `report.yield_rows` (the numbers of Annex-XXV) instead of reading
  Annexures.xlsx; `read_trends` removed; Generate Charts no longer needs 7.3 first.
- `ChartsPage`: grid of ICS / CES entry boxes (shaded = locked) under the tile, reloaded on season change and after
  a run; Generate Charts = check → save → charts (`_SeasonPage` hooks `_before_run` / `_after_run`); a note when the
  season's Annexures.xlsx predates the saved values.
- `confidential.ready` counts only computed rows (a typed current-year yield must not enable 6.5).

**Files** `krishi_soft/modules/m07_status_report/yields.py` (new), `charts.py`, `page_reports.py`,
`m06_estimates/confidential.py`; tests `test_m07_report.py` (`test_charts_without_annexures_or_yields`,
`test_typed_five_year_yields_saved_and_charted`; replaced `test_charts_need_annexures`); README.

**Verification**: 88 tests pass. Screenshot of 7.4 on the real files (read only): 10 KHARIF crops, JOWAR's earlier
years (typed in 6.3) filled, its 2025-26 ICS (6.4) shaded.

## 2026-12-04 — 7.3 Annexures: Annex-XXV yields filled in / edited on the screen before the annexures (F52)

**Request** (owner): Annex-XXV is prepared from these CSV files too; the user fills in or edits the values of each
crop for 5 years first; after submitting, the annexures are prepared.

**Design** (README Modules 7.3 / 7.4, §8 F52, §9)
- `yields.py` generalised from (Pooled, CES) to the four Annex-XXV lines `Central, State, Pooled, CES`:
  `YieldTable.values` / `locked` keyed by (crop_cd, year, line); `check(table, {(crop, year, line): text})`;
  `save(table, changes, source)` — ICS lines to their own estimate row (Pooled → Combined for cotton), CES to every
  estimate row of the crop incl. rows created in the same save (CES written last).
- `page_reports._YieldsPage` (from the F51 Charts page): grid with one row per crop line and one column per year
  (Annex-XXV's arrangement), check → save → make; `LINES`, `SOURCE`, `OTHER` per page. `AnnexuresPage` = all four
  lines, `entered in 7.3`, then `report.generate_annexures`; `ChartsPage` = Pooled + CES, `entered in 7.4`, then
  `charts.generate`. Each notes when the other workbook of the season predates the saved values.
  `report.Report.saved` added for the status line.

**Files** `krishi_soft/modules/m07_status_report/yields.py`, `page_reports.py`, `report.py`; tests
`test_m07_report.py` (F51 test on the new API; `test_annexure_xxv_from_typed_central_state_pooled_ces`;
`test_annexures_page_saves_typed_yields_then_generates` drives the 7.3 page in Tk: unreadable value refused with
nothing saved, then saved + Annexures.xlsx, grid reloaded; 7.4 shows Pooled / CES only); README.

**Verification**: 90 tests pass. Screenshots of 7.3 and 7.4 on the real files (read only): JOWAR's four lines with
earlier years from 6.3 and the 2025-26 ICS from 6.4 shaded.

## 2026-12-04 — No data entry on the Charts screen (F53)

**Request** (owner): don't give data entry on the Charts screen, for uniformity of Annexures and Charts.

**Design** (README Module 7.3 / 7.4, §8 F53, §9): `ChartsPage` is again a plain `_SeasonPage` (Generate Charts,
Open file / folder, status) — the F51 / F52 grid stays only on 7.3 Annexures (`_YieldsPage`, `entered in 7.3`).
`charts.generate` still reads the yields from each year's All_Crops.csv (F51), so the charts show exactly the
values entered / estimated for Annex-XXV; its hints for crops without yields now point to 7.3. `ChartsResult.saved`
removed; docstrings of `yields.py`, `confidential.ready` updated.

**Files** `krishi_soft/modules/m07_status_report/page_reports.py`, `charts.py`, `yields.py`,
`m06_estimates/confidential.py`; tests `test_m07_report.py`; README.

**Verification**: 90 tests pass; screenshot of 7.4 on the real files: tile, Open file / folder and status only.

## 2026-12-04 — 7.3 Annexures: four tabs for Annex-XVI, XVII, XVIII and XXV, values kept in CSV files (F54)

**Request** (owner): the Annexures page only offered entry of Annex-XXV; provide 4 tabs to enter the values of
Annex-XVI, XVII, XVIII and XXV — all prepared by hand from outside data — and save them in CSV files so next year
they are not typed again but picked up from the saved files.

**Design** (README Module 7.3, folder layout, `[files]`, §8 F54, §9)
- `m07_status_report/annex_manual.py` (no tkinter): `FIELDS` per annexure; `load` → `ManualTable` (selected and
  previous year — the two years of the sheets; values from `Annex_XVI.csv` / `Annex_XVII.csv` / `Annex_XVIII.csv`
  of each year's status-report folder; agency default *सांख्यिकी STATISTICAL*); `check` (number, NA or empty; agency
  any text; every unreadable value listed); `save` (rewrites only the touched season / crop rows of that year's file,
  utf-8-sig, atomic); `fill` (writes the sheets: state line, titles with the years, season line, crop names, values,
  XVII %age, XVIII `n (pct)`, XVI D:E merged; hides unused crop rows and the second-season blocks; warns over 10
  crops in XVII).
- Annex-XVII's estimated yield (% S.E.) under CES = the CES yield of Annex-XXV (All_Crops.csv): one value, one
  shared `StringVar` on both tabs, written by `report.generate_annexures` from All_Crops.csv (NA kept).
- Template: `tools/make_status_report_model.py` gets `MANUAL_OUT` (Annex-XVI / XVII / XVIII of `1Annexures(Bi).xlsx`,
  layout only) before Annex-XIX in `status_annexures_template.xlsx`; the model JSON is unchanged (verified equal; the
  model and Tables template files were restored byte-for-byte).
- `page_reports.AnnexuresPage` replaces `_YieldsPage` + `AnnexuresPage`: `ttk.Notebook` with the four tabs (height
  follows the selected tab), one `_before_run` checking both services, `_job` saving both then generating.
- `config.toml [files]`: `annex_xvi_csv`, `annex_xvii_csv`, `annex_xviii_csv`; `paths.annex_input_file`.

**Files** `krishi_soft/modules/m07_status_report/annex_manual.py` (new), `page_reports.py`, `report.py`;
`krishi_soft/core/paths.py`, `config.toml`, `tools/make_status_report_model.py`,
`resources/status_annexures_template.xlsx`; tests `test_m07_report.py`
(`test_annex_xvi_xvii_xviii_saved_per_year_and_written`; the Tk page test now checks the four tabs and the shared CES
box); README.

**Verification**: 91 tests pass. Screenshots of the four tabs on the real files (read only, nothing written under
`artifacts/`): XVI / XVIII two year rows, XVII 10 KHARIF crops with JOWAR's 2024-25 CES `NA` from All_Crops.csv,
XXV as before.

## 2026-12-04 — Annex-XVII: as many crop rows as the CES data has (F55)

**Request** (owner): instead of 10 crop rows, there may be as many crops as in the CES data received from outside —
let the user add as many rows as needed.

**Design** (README Module 7.3, §8 F55)
- `annex_manual.py`: Annex-XVII rows = Master List crops (key = crop code; CES yield shared with Annex-XXV) + added
  rows (key `+1`, `+2` …; fields `CROP_NM` (year '') and `PLANNED`, `ANALYSED`, `CES_YIELD` per year).
  `ManualTable.add_row`, `added`, `added_cd`; `load` turns every saved row of a crop outside this year's Master List
  into an added row, matched across the two years by name; `check` refuses values without a crop name and a name
  given twice (also against Master List names), parses the yield as 1000 / 1000(5.20) / NA; `save` rewrites the
  season's XVII rows of both years when anything changed (Master List crops with a value, added rows with a name —
  a cleared name drops the row); `xvii_rows` gives the sheet order.
- Workbook: `insert_rows(ws, at, count, like)` inserts the rows past the 10th crop row formatted as that row and
  moves merged cells, row heights / hidden flags and the print area below; the 10-crop warning is removed.
- `AnnexuresPage`: added rows with a name box and ✕, **+ Add crop row** under the grid (the tab is rebuilt from its
  `StringVar`s, so typed values stay); `self.entries` now points at the current boxes.

**Files** `krishi_soft/modules/m07_status_report/annex_manual.py`, `page_reports.py`; tests `test_m07_report.py`
(`test_annex_xvii_added_crop_rows`: 13 rows → 3 rows inserted with borders, second-season block shifted and hidden,
print area to row 34, added row CES / NA, refusals, next-year pick-up, page ✕ / Add crop row); README.

**Verification**: 92 tests pass; screenshot of the XVII tab on the real files with two rows added (not saved).
