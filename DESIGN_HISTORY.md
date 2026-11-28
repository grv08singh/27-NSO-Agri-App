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