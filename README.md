# Krishi-Soft — Application Design

Krishi-Soft is a Python desktop application (tkinter) for the Crop Cutting
Experiment (CCE) workflow: import each state's **Master List** of planned experiments, import the
received **Schedule 2.0** data, track receipt (**Control Register**, **NR list**), view/edit/print
schedules, **validate** them, and prepare **estimates**.

> This README is the living architecture document. Every design or behaviour change must be
> reflected here, and a dated entry added to [`DESIGN_HISTORY.md`](DESIGN_HISTORY.md).
> Status of each module is tracked in [§9 Module status](#9-module-status).

---

## Contents

1. [Tech stack](#1-tech-stack)
2. [Folder layout](#2-folder-layout)
3. [Architecture & modular-coding rules](#3-architecture--modular-coding-rules)
4. [Shared core (used by every module)](#4-shared-core-used-by-every-module)
5. [App flow & UI](#5-app-flow--ui)
6. [Modules 1 – 9](#6-modules)
7. [Data dictionary](#7-data-dictionary)
8. [Findings from the sample data & open questions](#8-findings-from-the-sample-data--open-questions)
9. [Module status](#9-module-status)
10. [Running & testing](#10-running--testing)

---

## 1. Tech stack

| Concern | Choice | Why |
|---|---|---|
| Language | Python 3.13 (project `.venv`) | already set up |
| UI | **tkinter + ttk** (standard library) | owner's choice (2026-11-28); no extra install, native Windows desktop window. Tiles = large `ttk.Button`s, dropdowns = `ttk.Combobox`, tables = `ttk.Treeview` (+ scrollbars), cell editing = `Entry` overlay on the Treeview, long jobs on a worker thread with a progress bar |
| Data | **pandas**, all CSVs read as `dtype=str` | codes have leading zeros (`0623`, `01`) that must never be lost |
| Excel | **openpyxl** (via pandas) | Master List `.xlsx` |
| Access `.mdb` | **pyodbc** + *Microsoft Access Driver (\*.mdb, \*.accdb)* | driver is present on this PC (64-bit ACE) |
| Word export | **lxml** + `zipfile` (ported from `c03_viewschedule.py`) | fills the `as20.docx` template without needing Word |
| Config | **config.toml** (stdlib tomllib) | all folder / file names in one editable file |
| Tests | **pytest** | pure service functions are tested without the UI |

Platform: Windows (Access driver, `os.startfile` for "open folder").

---

## 2. Folder layout

All folder and file names below come from **`config.toml`** (§2.1); the code never hard-codes them.

```
27-NSO-Agri-App/
├── app.py                          # entry point: python app.py
├── config.toml                     # every folder / file name the app uses (§2.1)
├── krishi_soft/
│   ├── config.py                   # loads config.toml (or the file named by env KRISHI_CONFIG)
│   ├── core/                       # shared, UI-free building blocks (§4)
│   │   ├── paths.py                #   every path is built here from config.toml, nowhere else
│   │   ├── years.py                #   "2025-26" <-> 2026 (UID) <-> 2025 (RC7 YR); year in file names
│   │   ├── codes.py                #   clean(), strip_zeros(), pad(), crop4(), crop_cd()
│   │   ├── uid.py                  #   ml_uid(), schedule_uid(), cropcode/state from EXPTID, part checks
│   │   ├── csv_store.py            #   read_csv_str(), write_csv_atomic(), replace_groups()
│   │   ├── lookups.py              #   crop_info.csv (CropInfo), state_info.csv (auto-registers new states)
│   │   ├── repo.py                 #   load/save Master List, RC7 and block CSVs (cached on mtime)
│   │   ├── schedule_rules.py       #   field-sync rules (WEIGHT->QTYG …) shared by M5 & M6
│   │   ├── report.py               #   RunReport: summary tables + ERROR/WARNING lines, saved to z99_logs
│   │   └── log.py                  #   app logger -> logs/krishi_soft.log
│   ├── modules/
│   │   ├── registry.py             # ordered ModuleSpec list -> builds the workspace left pane
│   │   ├── placeholder_page.py     # page for modules not yet specified (7, 8, 9)
│   │   ├── m01_master_list/        # reader.py (sheets, headers) + service.py   (UI = Home page)
│   │   ├── m02_import_schedules/   # mdb_reader.py + excel_reader.py (stub) + service.py + page.py
│   │   ├── m03_control_register/   # service.py + page.py
│   │   ├── m04_nr/                 # service.py + page.py
│   │   ├── m05_view_edit/          # service.py + docx_export.py (port of c03) + page.py
│   │   └── m06_validation/         # rules.py (rule registry) + service.py + page.py
│   └── ui/
│       ├── theme.py                # agriculture theme: palette, ttk styles, drawn FieldBanner / leaf / icon
│       ├── main_window.py          # Tk root: Home <-> Workspace frames, status bar, run_task()
│       ├── home.py                 # Home page: Year dropdown, Import Master List tile, 4x6 state tiles
│       ├── page_base.py            # ModulePage base class (title, subtitle, refresh())
│       ├── app_state.py            # AppState (app.ctx): year, state + change listeners
│       ├── table.py                # DataFrameTable: Treeview for a DataFrame, sort, select, editable cells
│       ├── components.py           # styles, tile_button, ReportView/report_dialog, open_folder
│       └── worker.py               # run_in_thread(): background jobs, results via root.after()
├── tools/create_shortcut.ps1       # creates the double-click Krishi-Soft.lnk shortcuts
├── resources/as20.docx             # Schedule 2.0 print template (copied from test-data/06_…)
├── resources/krishi_soft.ico       # app / shortcut icon
├── Import_MasterList/              # INPUT drop folder for Module 1 (*.xlsx, *.xls, *.csv)
├── Import_Schedules/               # INPUT drop folder for Module 2 (*.mdb, *.accdb; Excel later)
├── artifacts/                      # ALL app-generated data (git-ignored except a00_common_db)
│   ├── a00_common_db/              #   crop_info.csv, district_info.csv, state_info.csv (auto-built, editable)
│   ├── a01_MasterList_db/<State>/MasterList_<State>_<YYYY-YY>.csv
│   ├── a02_imported_Schedules/<State>/<YYYY-YY>/Sch20RC7.csv, Sch20Block*.csv
│   ├── a03_Control_Register/<State>/<YYYY-YY>/CR_RC7.csv
│   ├── a04_NR/<State>/<YYYY-YY>/<YYYY-MM-DD>/Central_NR.csv, State_NR.csv   (all seasons)
│   │                                        └── Season_<code>/Central_NR.csv, State_NR.csv   (one season)
│   ├── a05_Schedule_print/<State>/<YYYY-YY>/<UID>.docx, edit_log.csv
│   ├── a06_validation/<State>/<YYYY-YY>/validated/…, validation_failed.csv
│   └── z99_logs/                   #   <timestamp>_masterlist_errors.csv, _schedule_import_errors.csv
├── logs/krishi_soft.log            # application log (git-ignored)
├── tests/                          # pytest: each test runs on its own temp config + folders
├── test-data/                      # sample inputs + reference code (read-only)
├── README.md · DESIGN_HISTORY.md · CLAUDE.md
└── requirements.txt · pytest.ini
```

### 2.1 `config.toml`

| Section | Keys | Meaning |
|---|---|---|
| `[folders]` | `import_masterlist, import_schedules, artifacts, resources, logs` | top-level folders; relative paths resolve against the folder holding `config.toml`; absolute paths are allowed (e.g. a shared drive) |
| `[artifacts]` | `common_db, masterlist_db, imported_schedules, control_register, nr, schedule_print, validation, run_reports` | sub-folders of `artifacts` |
| `[files]` | `crop_info, district_info, state_info, masterlist ({state},{year}), control_register, central_nr, state_nr, validated_dir, validation_failed, ignored_errors, edit_log, schedule_docx ({uid}), schedule_template, app_log` | file names / patterns |
| `[import]` | `masterlist_patterns, schedule_patterns` | which files the import buttons pick up |

To run against another data location, copy `config.toml`, edit it, and start with
`set KRISHI_CONFIG=D:\path\my_config.toml` (the tests do this with a temporary config).

---

## 3. Architecture & modular-coding rules

```
          ┌──────────── UI layer (tkinter) ──────────────┐
 app.py ─►│ ui/main_window, ui/home, modules/mNN/page.py │   only talks to service.py
          └──────────────────────┬───────────────────────┘
                                 ▼
          ┌──────────── Service layer ───────────────────┐
          │ modules/mNN/service.py   (pure functions,    │   no tkinter import
          │ input: state, year, options → returns result │   unit-tested
          │ dataclass / DataFrame / RunReport + writes)  │
          └──────────────────────┬───────────────────────┘
                                 ▼
          ┌──────────── Core layer ──────────────────────┐
          │ paths(config.toml) · years · codes · uid ·   │   shared by all modules
          │ csv_store · repo · lookups · schedule_rules  │
          └──────────────────────────────────────────────┘
```

Rules every module follows:

1. **One package per module** (`mNN_<name>/`) with `service.py` (logic) and `page.py` (a `ModulePage`).
   `page.py` never reads/writes files itself; `service.py` never imports `tkinter`.
2. **No hard-coded paths**: names live in `config.toml`, paths are built only in `core/paths.py`.
   No UID/year logic outside `core/uid.py` / `core/years.py`.
3. **Modules communicate only through artifacts on disk**, loaded via `core/repo.py`. Exception:
   Module 4 calls Module 3's `build_cr_rc7()` (the brief makes NR reuse step 1 of Module 3).
4. **Registry-driven navigation**: `modules/registry.py` holds `ModuleSpec(number, title, page)`;
   the left pane and routing are generated from it. Adding a module = package + one registry line.
5. **Strings, not numbers**: every CSV is read with `dtype=str, keep_default_na=False` and written
   `encoding="utf-8-sig"` (Excel-friendly, keeps Hindi names). Numeric conversion only where maths happens.
6. **Atomic, idempotent writes**: write `*.tmp` then `replace()`. Re-running any module with the same
   inputs gives the same output (upsert by UID, never blind append).
7. **Every import returns a `RunReport`** (summary tables + ERROR / WARNING lines) shown on screen
   and saved under `artifacts/z99_logs/`.
8. **Caching**: `core/repo.py` caches loaded CSVs keyed on file path + mtime.
9. **Responsive UI**: imports, validation and reports run via `MainWindow.run_task()` →
   `ui/worker.py` (background thread); only the Tk thread touches widgets.

---

## 4. Shared core (used by every module)

### 4.1 Year handling — `core/years.py`
| Form | Example | Used in |
|---|---|---|
| **label** (canonical) | `2025-26` | folder names, file names, Year dropdown, ML `YEAR` column |
| **uid token** | `2026` (end year) | UID — as specified for the Master List |
| **RC7 `YR`** in the `.mdb` | `2025` (start year) | value received in `Sch20RC7.YR`; **stored by Module 2 as the end year `2026`** |

`normalize_label("2025-26" | "2025-2026" | "25-26") -> "2025-26"`, `year_from_filename(name)`,
`label_from_rc7_yr(2025) -> "2025-26"`, `uid_token("2025-26") -> "2026"`. Both UIDs are built from
the **label**, so Master List and schedules produce the same token (§8, F1) — verified: all 1,880
Tamil Nadu 2025-26 schedules in the sample `.mdb` match a Master List UID.

### 4.2 Codes — `core/codes.py`
- `clean()` → trimmed string, `''` for None/NaN, `'12.0' → '12'`.
- `strip_zeros("01") -> "1"`, `strip_zeros("0") -> "0"`, blank stays blank.
- `crop4("623") -> "0623"` — CROPCODE is always 4-digit, **including inside the UID**.
- `crop_cd("0311") -> "03"`, `crop_cd("1400") -> "14"` — always the first 2 digits of the 4-digit code
  (owner decision, F15).

### 4.3 UID — `core/uid.py`
```
ml_uid       = STATE _ YEAR _ SEASONCODE _ SAMPLE _ CROPCODE _ DISTRICT _ SELORDER _ EXPT   (Master List)
schedule_uid = STAT  _ YR   _ SESON      _ ST     _ CROPCODE _ DIST     _ VILL     _ EXPNO  (Sch20RC7)
```
Every component zero-stripped except CROPCODE (4-digit); year → uid token. A blank or non-numeric
part means no UID (the row is reported, not imported).
Worked example (Tamil Nadu, Kharif, Central, Sugarcane): ML row `33, 2025-26, 1, 1, 1400, 01, 01, 1`
and RC7 row `33, 2025, 1, 1, 1400 (from EXPTID), 01, 01, 1` → both give **`33_2026_1_1_1400_1_1_1`**.

### 4.4 Lookups — `artifacts/a00_common_db/`
| File | Columns | Source |
|---|---|---|
| `crop_info.csv` | `STATE, SEASON, CROPCODE, CROPNAME, CROP_CD, CROP_NM, MAX_WEIGHT` | **created / extended automatically by Module 1, then maintained by the owner**: each import appends every new STATE + SEASON + CROPCODE (CROPNAME = most common Master List name, CROP_CD = first 2 digits, CROP_NM = tidy name without `_UI`/`_IR` e.g. `JOWAR_UI → JOWAR`, MAX_WEIGHT blank); existing rows and the owner's edits are never changed. Key = `STATE` (2-digit) + `SEASON` (zero-stripped) + `CROPCODE` (4-digit). Used by M1 (`CROP_NM`) and M6 (`MAX_WEIGHT`, **grams**, compared with NETWEIGHT). M1 warns when a row's `CROP_CD` is not the first 2 digits of its CROPCODE (the app always uses the computed value). A key listed twice is reported as an ERROR and treated as unknown until fixed (F14). |
| `district_info.csv` | `STATE, STATENAME, DISTRICT, DISTRICTNAME, HDISTRICTNAME` | **created / extended automatically by Module 1**: one row per STATE + DISTRICT (2-digit); new districts get the most used Master List name (spellings differing only in case/spaces count as one; a WARNING lists other spellings when the district is first added) and STATENAME from state_info.csv. Owner's edits kept. |
| `state_info.csv` | `STATE` (2-digit), `STATENAME`, `SHORTSTATE`, `HOME_ORDER` | **created automatically** by Module 1: a new state code is added with the most common `STATENAME` of its Master List (title-cased) and the next `HOME_ORDER`. Edit it to rename a state or reorder the 24 Home tiles. `STATENAME` is the **only** name used for `<State name>` folders. |

### 4.5 Repositories — `core/repo.py`
- `masterlist_years()`, `states_with_masterlist(year)`, `load_masterlist(state, year)`.
- `schedule_table_file(state, year, table, stage="imported"|"validated")`, `load_table()`, `load_rc7()`,
  `load_all_tables()`; `save(df, path)` writes atomically and clears the cache entry.

### 4.6 Shared schedule rules — `core/schedule_rules.py`
Ported from `c04_datavalidation.after_edit()`; used by Module 5 (edit) and Module 6 (checks):
- crop `3000`/`2400`: `QTYG = WEIGHT`, `QTYP = NETWEIGHT`
- crop `2000` in state `21`: `NETWEIGHT = QTYP = WEIGHT × 10 / (L1 + L2) × 1000`
- other crops: `QTYG = WEIGHT`, `NETWEIGHT = QTYP = WEIGHT × 1000`
- `NETWEIGHT → QTYP`, `CROPCOND → CROPCON`, `AFF → AFFECT` = **first** code of AFF (`'4,9' → '4'`, F21)
- numbers compare with a tolerance (`6.175000000000001` = `6.175`, F22)

---

## 5. App flow & UI

```
Home ─(Year ▼)──────────────────────────────────────────────┐
  [ Import Master List ]  → Module 1                          │
  4 × 6 grid of state tiles (enabled if ML exists for Year) ──┼─► State workspace
                                                              │
State workspace                                               │
  top bar:  ⟵ Home   Year ▼   State ▼   (changeable on every page)
  left pane: 2 Import Schedules · 3 Control Register · 4 Generate NR · 5 View/Edit ·
             6 Validate · 7 Estimate · 8 Aggregation · 9 Module 9
  status bar: current task + progress bar
```

- **Home** (`ui/home.py`)
  - *Year* dropdown: values = `repo.masterlist_years()`; disabled with "No Master List imported yet" when empty.
  - Big tile **Import Master List** → runs Module 1 in the background, then a report window; if there
    are errors it is headed in red **"Master List has errors"**. Refreshes years and tiles.
  - 24 state tiles = first 24 rows of `state_info.csv` by `HOME_ORDER`; a tile is clickable only if
    `MasterList_<State>_<Year>.csv` exists. Clicking opens the workspace for that state.
- **Workspace** (`ui/main_window.py`): State dropdown lists only states with a Master List for the
  chosen year; changing Year/State calls `refresh()` on every open module page.
- One main window; Home and Workspace are frames swapped with `tkraise()`; the Schedule view in
  M5 is a frame inside the M5 page (Back returns to the search results).

### 5.1 Look & feel — `ui/theme.py`

| Element | Style |
|---|---|
| Palette | wheat-cream background `#F7F3E3`, leaf green `#2E7D32` / deep field green `#1B4D20`, harvest gold `#E0A526`, soil brown `#6D4C35` |
| Banner | `FieldBanner` canvas: sky gradient, sun, rolling hills, furrows, wheat stalks, leaf logo (Home: tall; workspace: compact with *State · Year*) |
| Navigation | dark-green sidebar, current module highlighted; gold *Home* button on a light-gold toolbar |
| Actions | big green tile buttons; gold *Submit* / *Close*; white state cards with gold hover, greyed when disabled |
| Tables | green headings, striped rows, selected row light green, editable cells pale green, edited cells gold; column widths measured from the font |
| Messages | red banner for errors, green banner for success; green status bar with gold progress (shown only while busy) |
| Other | Segoe UI fonts, generated leaf window icon, Windows DPI awareness (sharp text); window opens maximised |

Artwork is drawn on Tk canvases — no image files, and no emoji (Tk 8.6 cannot draw characters
outside the Basic Multilingual Plane reliably).

---

## 6. Modules

Each module section: **Purpose · UI · Input · Process · Output · Code**.

### Module 1 — Import Master List  `m01_master_list/`

**Purpose** Import Master Lists received from states into the app database.
**UI** Home page tile *Import Master List* → progress bar (background thread) → report window with
tabs *Errors & warnings*, *Sheets read* (file, sheet, rows read / imported / not imported) and *Saved*
(state, year, new / updated / unchanged rows). If anything was rejected the window is headed in red
**"Master List has errors"**; the lines (`LEVEL, FILE, SHEET, ROW, YEAR, ERROR`) are also saved as
`artifacts/z99_logs/<timestamp>_masterlist_errors.csv`.
**Input** Every `*.xlsx / *.xls / *.csv` in `Import_MasterList/` (recursive). Samples: `test-data/01_Master List/`.

**Process** (`reader.py` → `service.py`)
1. **Read every sheet** of every workbook. For each sheet, find the header row in the first 10 rows
   (row containing `YEAR`, `SEASONCODE`, `CROPCODE` after normalising); skip sheets without one
   (pivot/summary sheets).
2. **Normalise headers**: keep the part before `/` (bilingual headers such as `STATE /राज्य संकेतांक`,
   Punjab & Haryana Kharif), remove spaces, upper-case, alias `PRITID→PRTID`, blank header after
   `SEASONNAME → HSEASONNAME`.
3. **Normalise values**: trim; `CROPCODE → crop4()`; `STATE` 2-digit; if `STATE` column is missing or
   blank, take it from `EXPTID[1:3]` (EXPTID = sample·state·district·selorder·cropcode·expt).
   `ROCODE` is **not** used for state (Puducherry uses RO 332 of Tamil Nadu).
4. **Expected-year check**: the expected year comes from the **file name** (`2025-26`, or the short
   form `25-26` → `2025-26`). Rows whose `YEAR` differs (e.g. a stale `Sheet1` of 2022-23 inside a
   2025-26 workbook) are **not imported**; each such sheet gives one error line
   (`"YEAR 2022-23 found, file is for 2025-26 — <n> rows not imported"`). A file name with no year
   → the whole file is not imported (`"year missing in file name"`).
5. **crop_info.csv**: append the STATE + SEASONCODE + CROPCODE combinations not yet listed
   (`lookups.add_missing_crops()`, see §4.4) — shown in the report tab *crop_info.csv — added*;
   likewise `district_info.csv` (`add_missing_districts()`, tab *district_info.csv — added*).
   **No duplicate rows**: both files are kept at one row per key (crop: STATE + SEASON + CROPCODE;
   district: STATE + DISTRICT; `1` = `01`). A repeated key already in the file is removed — the first
   row is kept — and each removed row is listed as a WARNING. Existing rows are otherwise never changed.
   **Derived columns**: `UID` (§4.3), `CROP_CD` (§4.2), `CROP_NM` (lookup in `crop_info.csv` on
   `STATE + SEASONCODE + CROPCODE`; no match → row is still imported with blank `CROP_NM` and a
   warning line in the error panel), `TIMESTAMP` (`YYYY-MM-DD HH:MM:SS`).
6. **Reject** rows with a blank or non-numeric UID component (e.g. `STATE='e'` from a malformed
   EXPTID in the Karnataka Kharif file) — one error line per row.
7. **De-duplicate by UID**: the same rows appear on several sheets/files (e.g. `Sheet1` + `FINAL`,
   `…Zaid.xlsx` + `…Zaid_updated.xlsx`); the row from the most recently modified file wins.
8. **Split** by `STATE` (→ `STATENAME` from `state_info.csv`; unknown codes are added to it) and `YEAR` label, and **upsert by UID**
   into the existing CSV: unchanged rows keep their original `TIMESTAMP`, new/changed rows get the
   current one. Input files are left in place (re-import is idempotent).

**Output** `artifacts/a01_MasterList_db/<State>/MasterList_<State>_<YYYY-YY>.csv`
— all Master List columns + `UID, CROP_CD, CROP_NM, TIMESTAMP`; import report in `z99_logs/`.

### Module 2 — Import Schedules  `m02_import_schedules/`

**Purpose** Import Schedule 2.0 data: one `Sch20RC7` row per schedule plus its block-wise rows.
**UI** Workspace → Module 2 page → tile *Import Schedules* → report per file/table/state/year.
**Input** `Import_Schedules/*.mdb` (sample `test-data/02_ics/NSSAS2025.mdb`); Excel = later (`excel_reader.py` stub raising `NotImplementedError`).

**Process**
1. `mdb_reader.py`: **copy the `.mdb` to a temp folder and open the copy** (opening an `.mdb`
   with the Access driver can rewrite the file — finding F16), then with pyodbc read `Sch20RC7` and all `Sch20Block*` tables (Block1, 2, 3,
   3p1, 4, 5p1, 5p2, 5p3, 6, 7, 8P1, 8P2, 9P1, 9P2, 10, 12) plus `EXPTMASTER`. Use
   `SELECT *` + `cursor.description` (pyodbc `columns()` fails on this driver with a UTF-16 error).
2. **RC7**: `CROPCODE = EXPTID[7:11]` (chars 8–11, 1-based); `UID = schedule_uid(row)`; `TIMESTAMP`.
   UID and year folder are worked out from the received `YR` (start year); then **`YR` is stored as
   the end year** of the agricultural year — `2025` (2025-26) → `2026`, `2024` → `2025`, for every year
   — so it matches the year token in the UID. Re-importing replaces previously stored rows.
3. **Block tables** carry only `EXPTID`; their `UID` is taken from the RC7 row with the same `EXPTID`
   in the same `.mdb` (tables are linked on EXPTID). Fallback: `EXPTMASTER` (has YEAR, SEASONCODE)
   + EXPTID parts. Rows that still have no UID go to the report as orphans.
4. **Split** by state (`STAT`) and year (`label_from_rc7_yr(YR)`) — one `.mdb` can hold several
   states (sample: 33 Tamil Nadu + 34 Puducherry).
5. **Upsert**: for each UID present in the import, **replace all its rows** in each table
   (handles a schedule whose number of block rows changed); keys = `UID` (+`SRL`, +`SRL2` for 5p3).
6. Schedules of a state/year that has **no Master List are not imported** (ERROR line, same rule as
   Module 1's unexpected years) — the sample's 7 stray RC7 rows with `YR` 2018 / 2024 fall here.
   Schedules whose UID is not in an existing Master List are imported with a WARNING.
7. Result on the sample `.mdb` (1.7 s): Tamil Nadu 2025-26 = 1,880 schedules (all UIDs in the Master
   List), Puducherry 2025-26 = 60; the source `.mdb` stays byte-identical.

**Output** `artifacts/a02_imported_Schedules/<State>/<YYYY-YY>/Sch20RC7.csv` and
`Sch20Block1.csv … Sch20Block12.csv` — original columns + `UID, TIMESTAMP` (+`CROPCODE` in RC7).

### Module 3 — Control Register  `m03_control_register/`

**Purpose** Planned / Received / Harvested / Missed / Lost / Rejected / NR counts for Central and State samples.
**UI** **Season** dropdown at the top (the seasons present in the state's Master List, shown as
`SEASONCODE · SEASONNAME`, e.g. `1 · KHARIF`, `4 · RABI`; first season pre-selected) + two tiles,
each showing two tables **for the selected season only** — **Central on the left, State on the right**
(side-by-side panes, divider centred, draggable; columns fit the pane width; code and name shown in
one column, e.g. `331 COIMBATORE`, `0311 JOWAR_UI`):
- *Generate Control Register* — Central by Regional Office (+ TOTAL), State as one total row.
- *Crop-Wise Control Register* — Central and State **by crop** (`CROPCODE`, `CROPNAME` + the same
  measures, TOTAL row last; name = Master List CROPNAME so `JOWAR_UI` / `JOWAR_IR` stay apart).

A tile click always rebuilds the register (picks up new imports). Changing the season re-filters the
current view instantly; changing Year/State reloads the season list and clears the tables. + *Open folder*.
**Input** Master List (M1) + `Sch20RC7.csv` (M2) of the selected state/year.

**Process** (`build_cr_rc7()` is reused by Module 4)
1. **Left join** ML (left) ⟕ RC7 (right) on `UID`: keep all ML columns (incl. `UID`) and all RC7
   columns except its `UID`; RC7 columns that clash with ML names (e.g. `TIMESTAMP`) get prefix `RC7_`.
2. Aggregations (`count` = non-blank):

| Measure | Rule |
|---|---|
| Plan | number of rows |
| Received | count of `RC` |
| Harvested | count `STAGIN == 1` |
| Missed | count `STAGIN == 2` |
| Lost | count `STAGIN == 3` |
| Rejected | count `REJ == 1` |
| NR | Plan − Received |

3. **Season filter**: summaries use only rows whose Master List `SEASONCODE` equals the selected
   season (leading zeros ignored) — `seasons()`, `for_season()`; `ControlRegister.central(season)` /
   `.state(season)` (by RO) and `.central_by_crop(season)` / `.state_by_crop(season)` (`crop_summary()`).
4. **Central** = rows with `SAMPLE == 1`, grouped by `ROCODE, RONAME`; **State** = `SAMPLE == 2`, one total.
   The filter uses the Master List's `SAMPLE`, not RC7's `ST`, because `ST` is blank for unreceived
   schedules and they must still count in *Plan* and *NR* (finding F4).

**Output** `artifacts/a03_Control_Register/<State>/<YYYY-YY>/CR_RC7.csv` (the joined table, **all
seasons** — Module 4 uses it). Sample: Tamil Nadu Central Kharif 640 planned / 631 received, Rabi 560 / 539.

### Module 4 — Generate NR  `m04_nr/`

**Purpose** Lists of non-received schedules.
**UI** **Season** dropdown (*All seasons* + every `SEASONCODE · SEASONNAME` of the state's Master List,
same list as Module 3; preselected when the state has only one season) + tile *Generate NR* → both lists
on screen, captioned with the season + **Open folder** button (`os.startfile`). Changing the season clears
the lists until *Generate NR* is clicked again.
**Input** Same as Module 3 (calls `m03.service.build_cr_rc7()` and refreshes `CR_RC7.csv`, all seasons).

**Process** `generate(state, year, today, season=None)`
- Season filter (in code, `m03.service.for_season`): Master List `SEASONCODE` = selected code, leading
  zeros ignored; `None` = all seasons.
- NR rows = joined rows where `RC` is blank (finding F5).
- Central: `SAMPLE == 1`, columns `SEASONCODE, RONAME, CROPCODE, CROP_NM, DISTRICT, DISTRICTNAME, SELORDER, EXPT`,
  sorted by `SEASONCODE, RONAME, CROPCODE, DISTRICT, SELORDER, EXPT`.
- State: `SAMPLE == 2`, columns `SEASONCODE, CROPCODE, CROP_NM, DISTRICT, DISTRICTNAME, SELORDER, EXPT`,
  sorted by `SEASONCODE, CROPCODE, DISTRICT, SELORDER, EXPT`.
- `CROP_NM` is looked up in `crop_info.csv` (STATE + SEASONCODE + CROPCODE) **each time NR is
  generated**, so corrections to crop_info appear without re-importing; blank when the crop is not
  listed. `DISTRICTNAME` comes from the Master List.

**Output** `artifacts/a04_NR/<State>/<YYYY-YY>/<YYYY-MM-DD>/Central_NR.csv` and `State_NR.csv` for all
seasons; for one season in the sub-folder `Season_<code>/` (name from `[files] nr_season_dir` in
config.toml), so season and all-season lists of the same day do not overwrite each other. A re-run on the
same day for the same choice overwrites those files. Sample (Tamil Nadu): all 30 central / 70 state =
Kharif 9 / 22 + Rabi 21 / 48.

### Module 5 — View and Edit Schedules  `m05_view_edit/`

**Purpose** Find a schedule, view all its blocks, edit Block 5.1 / 9.1, export to Word.
**UI**
- *Search page*: optional fields Season (`SESON`→`SEASONCODE`), Sample (`ST`→`SAMPLE`), Crop code
  (4-digit), District (`DIST`→`DISTRICT`), Village (`VILL`→`SELORDER`) + **Submit**.
  Comparison is zero-insensitive (`01` = `1`). Results = filtered Master List rows in a single-select
  `DataFrameTable` (Treeview, `selectmode="browse"`) with a *Received* column. **View Schedule**
  is enabled once a row is selected.
- *Schedule page*: a `ttk.Notebook` with one tab per block (RC7, Block 1 … 12) showing that UID's rows.
  Buttons: **⟵ Back** · **Edit** · **Export to Word**.
  - **Edit**: Block 5.1 (`Sch20Block5p1`) and Block 9.1 (`Sch20Block9P1`) cells become editable
    (double-click → `Entry` overlay; changed cells highlighted);
    **Save** appears only when something changed.

**Process**
- `search(state, year, filters)` → DataFrame; `load_schedule(uid)` → `{table: DataFrame}`.
- `save_edits(state, year, uid, edited)`: apply `core/schedule_rules.py` (Block 9.1 SRL 1 drives
  CROPCON/AFFECT) to keep RC7 and Block 5.1 NETWEIGHT in sync (`QTYG, QTYP, CROPCON, AFFECT`),
  write the block CSV(s) + `Sch20RC7.csv` atomically, append every changed value
  to `artifacts/a05_Schedule_print/<State>/<YYYY-YY>/edit_log.csv` (time, UID, table, SRL, field,
  old, new). An edited schedule must be re-validated (Module 6).
- `docx_export.py` = port of `test-data/06_Schedule_Print_Copy/c03_viewschedule.py`: keep
  `CODED / M_BLOCK / HEADER / FORMATS`, `build_values()`, `fill_document()`; template path →
  `resources/as20.docx`; input = ML row + blocks of one UID; drop the Word-COM PDF batch (not required).

**Output** `artifacts/a05_Schedule_print/<State>/<YYYY-YY>/<UID>.docx` (+ `edit_log.csv`).

### Module 6 — Validate Schedules  `m06_validation/`

**Purpose** Validations required before estimation.
**UI** Tile *Validate Schedules* → result banner (checked / passed — incl. "with ignored errors" — / failed),
warnings, table of failures, *Open folder*. In the failures table rows can be selected one, several
(Ctrl / Shift + click) or all (*Select all*); *Ignore errors → add to validated* (with confirmation)
ignores **all current errors of the selected schedules** and re-validates at once, so they move to
`validated/` and leave the failed list.
**Input** `a02_imported_Schedules/<State>/<YYYY-YY>/` (RC7 + blocks), `crop_info.csv` (`MAX_WEIGHT`).

**Process**
1. Delete `artifacts/a06_validation/<State>/<YYYY-YY>/validation_failed.csv` if present.
2. Build one row per UID as in c04 `experiments()`: RC7 + Block 9.1 (SRL 1) + Block 5.1 + Block 10.
3. Run the **rule registry** (`rules.py`, each rule = `fn(row, ctx) -> list[(ERROR_FIELD, ERROR)]`),
   ported from `c04_datavalidation.py`:

| Rule | Fails when | ERROR_FIELD |
|---|---|---|
| `missing_blocks` | Block 9.1 / 5.1 / 10 row absent | table name |
| `above_max` | `NETWEIGHT ≥ MAX_WEIGHT` (crop_info, by STATE + SEASON + CROPCODE) | `NETWEIGHT` |
| `below_min` | `NETWEIGHT < MIN_WEIGHT` and `CROPCOND ≠ 4` — **active only if a `MIN_WEIGHT` column is added to crop_info** | `NETWEIGHT` |
| `poor_crop_no_cause` | `CROPCOND ∈ {3,4}` and every AFF code is 0 | `CROPCOND/AFF` |
| `good_crop_affected` | `CROPCOND ∈ {1,2}` and any AFF code ≠ 0 (AFF may be a list, `3,4`) | `CROPCOND/AFF` |
| `rejected` | `REJ == 1` | `REJ` |
| `rc7_out_of_sync` | `QTYG/QTYP/CROPCON/AFFECT` differ from block values per §4.6 | field |

   Blank `MAX_WEIGHT` for a crop → rule skipped and listed as a warning (not a failure).
4. **Passed** UIDs → copy their RC7 + all block rows into `validated/` (the folder is rebuilt on each
   run so a schedule that now fails is removed from it).
5. **Failed** → one line per error.
6. **Ignored errors**: `ignore_errors(state, year, uids)` appends the schedules' current errors to
   `ignored_errors.csv` (`IGNORED_ON, UID` + failed-list columns; no duplicate lines) and validates again.
   During validation an error matching UID + ERROR_FIELD + exact ERROR text in that file does not count;
   a schedule whose errors are all ignored passes (counted in `ignored`). If data changes and a
   *different* error appears, the schedule fails again (only the new error is listed). To undo, delete
   lines from `ignored_errors.csv` and validate again.
6. Result on the sample (Tamil Nadu 2025-26): 1,880 checked, 1,729 passed, 151 failed (291 error lines:
   RC7 values differing from the blocks, missing Block 5.1/9.1/10 rows, condition/affected mismatches, 2 rejected).

**Output**
- `artifacts/a06_validation/<State>/<YYYY-YY>/validated/Sch20RC7.csv`, `Sch20Block*.csv`
- `artifacts/a06_validation/<State>/<YYYY-YY>/ignored_errors.csv` (errors the user chose to ignore)
- `artifacts/a06_validation/<State>/<YYYY-YY>/validation_failed.csv` with columns
  `STAT, YR, SESON, ST, CROPCODE, DIST, VILL, EXPNO, CROPER, ERROR_FIELD, ERROR` (also shown on screen;
  `CROPER` is copied from that schedule's Sch20RC7 row for information — it does not change any check).

### Module 7 — Estimate Preparation  `m07_estimate/`  *(specification incomplete)*

**Given** Home page fields Season (`SESON`), Sample (`ST`), Crop code (4-digit).
**Proposed** (from the legacy `test-data/04_estimate/ESTIMATE.accdb`, to be confirmed):
- Input = `a06_validation/…/validated/` only.
- District-wise table: villages (SELORDER) × experiments, `NETWEIGHT` per plot, counts of
  Good/Normal/Below-normal/Damaged, Analysed/Missed/Lost/Rejected/NR, yield-class distribution.
- Per crop parameters (conversion factor from plot size, driage ratio, recovery ratio) and district
  area → district & state average yield (kg/ha) and its variance / %SE (two-stage: village → experiment).
- Output `artifacts/a07_estimate/<State>/<YYYY-YY>/<SEASON>_<SAMPLE>_<CROPCODE>/…`.

**Needed before build**: formulas, the source of district areas, conversion/driage/recovery tables.

### Module 8 — Aggregation  `m08_aggregation/`  *(specification incomplete)*

The brief currently copies Module 6's text ("Validate Schedules … executes module 6"). Proposed
scope: combine Module 7 estimates (Central + State samples, seasons, districts → state) using
area weights. **Needed**: purpose, inputs, outputs.

### Module 9 — reserved

The workspace lists "modules 2 to 9", but Module 9 is not defined. Modules 7, 8 and 9 are registered
with `placeholder_page.py` so the left pane matches the brief; the owner will provide their details.

---

## 7. Data dictionary

**Master List** (input columns, 29): `YEAR, SEASONCODE, SEASONNAME, HSEASONNAME, SAMPLE, SAMPLENAME,
SHORTSAMPLE, HSAMPLENAME, STATE, STATENAME, SHORTSTATE, HSTATENAME, ROCODE, RONAME, HRONAME, SROCODE,
SRONAME, HSRONAME, DISTRICT, DISTRICTNAME, HDISTRICTNAME, SELORDER, EXPT, CROPCODE, CROPNAME,
HCROPNAME, STATUS, EXPTID, PRTID` + added `UID, CROP_CD, CROP_NM, TIMESTAMP`.

Codes: `SEASONCODE` e.g. 1 Kharif · 4 Rabi · 5 Summer (full list from `SEASONNAME` in the data); `SAMPLE` 1 Central · 2 State;
`EXPTID` = `SAMPLE(1) STATE(2) DISTRICT(2) SELORDER(2) CROPCODE(4) EXPT(1)`.

**Sch20RC7** key columns: `EXPTID, SRL, RC, ST, YR, SESON, CROP, STAT, DIST, VILL, EXPNO, STAGIN
(1 harvested · 2 missed · 3 lost), QTYG, QTYP, REJ, CROPCON, AFFECT …` + `CROPCODE, UID, TIMESTAMP`.

**Field mapping ML ↔ RC7**: `STATE↔STAT, YEAR↔YR, SEASONCODE↔SESON, SAMPLE↔ST, DISTRICT↔DIST,
SELORDER↔VILL, EXPT↔EXPNO, CROPCODE↔EXPTID[7:11]`.

**Block tables** (all keyed by `EXPTID`, multi-row ones by `SRL`): Block1 (village, inspection),
Block2 (survey/field), Block3/3p1 (plot), Block4, Block5p1 (harvest weight `WEIGHT, NETWEIGHT`),
Block5p2/5p3 (multiple pickings), Block6 (equipment), Block7, Block8P1/P2 (inputs), Block9P1
(`CROPCOND, AFF`), Block9P2, Block10 (`CF, L1, L2, REMARKS`), Block12 (dates, supervisor).

---

## 8. Findings from the sample data & open questions

Found while inspecting `test-data/` (2026-11-28). The decisions below are the defaults built into this
design; **items marked ❓ need the owner's confirmation**.

| # | Finding | Design decision |
|---|---|---|
| F1 ❓ | ML `YEAR` = `2025-26` and the UID must use `2026`; RC7 `YR` = `2025` for the same season. Using `YR` as-is would make the M3 join match nothing. | Both UIDs use the year label → end year (`2026`); RC7 `YR` is read as the start year. |
| F2 ❓ | "Remove leading zeros from every part" conflicts with "CROPCODE should be 4-digit". | CROPCODE stays 4-digit in the UID; all other parts stripped. |
| F3 ✔ | Workbooks have several sheets: duplicates (`Sheet1`+`FINAL`), pivot sheets without headers, **old years** (Karnataka `Sheet1` = 2022-23; Rajasthan "2025-26 kharif" file contains only 2019-20/2020-21 sheets). Duplicate files too (`…_updated.xlsx`, `(1).xlsx`, `UP/New folder`). | Read every sheet with a header; de-duplicate by UID. **Owner decision (2026-11-28): rows of an unexpected year are not imported and are shown in the on-screen "Master List has errors" panel.** Expected year = year in the file name. Note: `Gujarat/Final R & S Master List 2.0 GJ 2024-25 …xlsx` holds 2025-26 rows, so it is rejected until renamed. |
| F4 | M3 says "filter ST=1"; `ST` comes from RC7 and is blank for unreceived rows. | Filter on ML `SAMPLE`. |
| F5 | M4 says filter `ST=1` and keep columns — that is the full plan, not the NR list. | NR = rows with blank `RC`, filtered on ML `SAMPLE`. |
| F6 | Some sheets lack the `STATE` column (Haryana Kharif, Rajasthan Rabi); headers vary (`Year`, `PRITID`, padded names, blank header). | Header normaliser + alias map; state from `EXPTID`. |
| F7 | Block tables have only `EXPTID`; UID parts (season, year) live in RC7. | Block UID inherited from RC7 via EXPTID (fallback EXPTMASTER). 33 RC7 rows have no Block 1 → flagged by M6 `missing_blocks`. |
| F8 ✔ | RC7 contains stray rows with `YR` 2018 / 2024. | Not imported (no Master List for those years) — ERROR line in the report. |
| F9 ✔ | `crop_info.csv` now supplied by the owner (key STATE + SEASON + CROPCODE, includes `MAX_WEIGHT`). | M1 looks up `CROP_NM` on the 3-part key; M6 uses `MAX_WEIGHT` as the maximum yield; no separate `yield_limits.csv`. |
| F14 ✔ | `crop_info.csv` had duplicate keys (`33,1,1211/1212` = MAIZE and COTTON_A). | **Fixed by the owner (2026-11-28)**: MAIZE is now `0611/0612`. The check stays: a duplicate key is an ERROR line and is treated as unknown; the import continues. |
| F15 ✔ | `crop_info.csv` stores `CROP_CD` 2-digit padded (`03`); the brief's rule gave `3` for `0311`. | **Owner decision (2026-11-28): `CROP_CD = 03`** — first 2 digits of the 4-digit code. crop_info rows `0611/0612` (MAIZE) carry `12` instead of `06` → M1 warning. |
| F16 | Reading `NSSAS2025.mdb` through the Access ODBC driver rewrote the file (16.2 MB → 10.3 MB, git shows it modified). | M2 always copies an `.mdb` to a temp folder and reads the copy. |
| F17 ✔ | `MAX_WEIGHT` unit. | **Owner (2026-11-28): grams** — same unit as `NETWEIGHT`, compared directly. All `MAX_WEIGHT` values are still blank, so the check is skipped (warning per crop) until filled. Minimum check off until a `MIN_WEIGHT` column exists. |
| F18 | `crop_info.csv` covers only Tamil Nadu (seasons 1, 4); Puducherry and other states have no rows. | Missing crop → blank `CROP_NM` + warning; `above_max` skipped. |
| F10 | M3 says "keep UID from left and all columns from right" but M3/M4 need ML columns (`RONAME`, `SELORDER`…). | Keep all ML columns + RC7 columns. |
| F11 | M6 asks to "add rows" to `validated/`. | Rebuilt per run so a schedule that later fails does not stay "validated". |
| F12 ❓ | Module 7 incomplete, Module 8 text copied from Module 6, Module 9 undefined. | Placeholders + proposals in §6. |
| F13 ❓ | Which 24 states fill the 4×6 grid? 22 state folders exist in the test data. | Configured by `HOME_ORDER` in `state_info.csv` (auto-filled in import order; editable). |
| F19 | Bilingual headers (`STATE /राज्य संकेतांक`) in Punjab and Haryana Kharif files. | Header = text before `/`. |
| F20 | One Karnataka Kharif row has `STATE = e` / EXPTID `2e030205121`. | Non-numeric UID parts → row rejected with ERROR. |
| F21 | Block 9.1 `AFF` can hold several codes (`3,4`, `4,9`); RC7 `AFFECT` holds the first one. | `AFFECT` = first code; AFF rules look at all codes. |
| F22 | RC7 `QTYG` has float noise (`6.175000000000001` vs WEIGHT `6.175`). | Numbers compare with a tolerance. |
| F23 | Real RC7 ≠ block differences exist (e.g. QTYG 10.26 vs WEIGHT 15.26; CROPCON 2 vs CROPCOND 3). | Reported by M6 `rc7_out_of_sync`; fix by editing in M5 (sync rules update RC7). |

---

## 9. Module status

| Module | Design | Code | Tests |
|---|---|---|---|
| Core (`config.toml`, `paths, years, codes, uid, csv_store, repo, lookups, schedule_rules, report`) | ✅ | ✅ | ✅ |
| Home page + workspace shell + registry (tkinter) | ✅ | ✅ | smoke-tested |
| M1 Import Master List | ✅ | ✅ | ✅ + all sample files |
| M2 Import Schedules (mdb) | ✅ | ✅ | sample `.mdb` |
| M2 Import Schedules (Excel) | ⏸ later | stub | — |
| M3 Control Register | ✅ | ✅ | ✅ |
| M4 Generate NR (season filter) | ✅ | ✅ | ✅ |
| M5 View / Edit / Export | ✅ | ✅ | ✅ |
| M6 Validate Schedules | ✅ | ✅ | ✅ |
| M7 Estimate Preparation | 🟡 awaiting spec | placeholder page | — |
| M8 Aggregation | 🟡 awaiting spec | placeholder page | — |
| M9 | ⬜ awaiting spec | placeholder page | — |

**Next**: Modules 7–9 when the owner provides their details; Excel schedule import.

---

## 10. Running & testing

```powershell
.venv\Scripts\activate
pip install -r requirements.txt      # pandas openpyxl pyodbc lxml pytest  (tkinter ships with Python)
python app.py                        # folders/files from config.toml
```

**Double-click start**: use the **Krishi-Soft** shortcut (Desktop or project folder). It runs
`.venv\Scripts\pythonw.exe app.py` (no console window) with the leaf icon `resources\krishi_soft.ico`;
a start-up error appears in a message box and in `logs\krishi_soft.log`. Shortcuts hold absolute
paths (git-ignored) — after moving the folder or on a new PC recreate them with:

```powershell
powershell -ExecutionPolicy Bypass -File tools\create_shortcut.ps1     # add -NoDesktop for the project folder only
```

```powershell
pytest                               # 24 tests, ~2 s
```

Workflow: put Master List workbooks in `Import_MasterList/` → Home → *Import Master List* →
pick Year → click a state → put `.mdb` files in `Import_Schedules/` → Module 2 → Modules 3–6.

Tests (`tests/`) each run on a temporary `config.toml` and folders, with small fixtures (a few Master
List rows, a tiny RC7/blocks set). They cover UID/year/code helpers, config-driven paths, sheet/year
checks and timestamp-preserving re-import, Control Register counts, NR selection, search / edit-sync /
Word export, validation output and each rule.
