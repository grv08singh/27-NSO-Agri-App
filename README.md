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
6. [Modules 1 – 7](#6-modules)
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
| PDF | **Microsoft Excel** through PowerShell COM (`core/office.py`) | 6.5 *Save Estimate PDF*: the crop workbook exactly as Excel prints it; no extra Python package |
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
│   │   ├── office.py               #   Excel -> PDF through PowerShell COM (6.5)
│   │   ├── schedule_rules.py       #   field-sync rules (WEIGHT->QTYG …) shared by M5 & M6.1
│   │   ├── report.py               #   RunReport: summary tables + ERROR/WARNING lines, saved to z99_logs
│   │   ├── inbox.py                #   files waiting in a drop folder; imported ones moved to its _Processed/
│   │   ├── done_log.py             #   done_log.csv: a crop's step done for its current inputs (F47)
│   │   └── log.py                  #   app logger -> logs/krishi_soft.log
│   ├── modules/
│   │   ├── registry.py             # ordered ModuleSpec list -> builds the workspace left pane
│   │   ├── m01_master_list/        # 1.1: reader.py + checks.py + service.py (UI = Home box); 1.2 / 1.3: edit_info.py + page_edit.py (Home boxes -> own window)
│   │   ├── m02_import_schedules/   # mdb_reader.py + excel_reader.py (stub) + service.py + page.py
│   │   ├── m03_control_register/   # service.py + page.py
│   │   ├── m04_nr/                 # service.py + page.py
│   │   ├── m05_view_edit/          # service.py + docx_export.py (port of c03) + page.py
│   │   ├── m06_estimates/          # 6.1: validation.py + validation_rules.py (rule registry) + page_validation.py;
│   │   │                           #   6.2-6.5: calc.py (Access port), prepare/info/ttest/confidential.py,
│   │   │                           #   data.py, store.py, excel.py, selection.py, done.py, page_*.py
│   │   └── m07_status_report/      # 7.1 rc7.py + rc7_cleaning.py (RC7 cleaning script) + page_rc7.py;
│   │                               #   7.2-7.4 report_model.py, status_sheets.py, inputs.py, report.py,
│   │                               #   charts.py, page_reports.py (formulas evaluated by core/xlcalc.py)
│   └── ui/
│       ├── theme.py                # agriculture theme: palette, ttk styles, drawn FieldBanner / leaf / icon
│       ├── main_window.py          # Tk root: Home <-> Workspace frames, status bar, run_task()
│       ├── home.py                 # Home page: Year dropdown, Master List tile (-> Module 1), 4x6 state tiles
│       ├── page_base.py            # ModulePage base class (title, subtitle, refresh())
│       ├── app_state.py            # AppState (app.ctx): year, state + change listeners
│       ├── table.py                # DataFrameTable: Treeview for a DataFrame, sort, select, editable cells
│       ├── tickgrid.py             # TickGrid: tick boxes in columns (crop choices of Modules 4, 6, 7)
│       ├── scaling.py              # one scale factor for screen size + Windows scaling, px() (§5.2)
│       ├── scroll.py               # FitScroll page holder + one mouse-wheel handler (§5.2)
│       ├── components.py           # styles, tile_button, ReportView, open_folder, open_file
│       └── worker.py               # run_in_thread(): background jobs, results via root.after()
├── tools/create_shortcut.ps1       # creates the double-click Krishi-Soft.lnk shortcuts
├── tools/make_lgd_villages.py      # builds a00_common_db/lgd_villages.csv.gz from the DGCES mapping (Module 2)
├── tools/make_district_info.py     # rebuilds a00_common_db/district_info.csv from the Master Lists in Import_MasterList, then DIST_LGD
├── tools/add_district_lgd.py       # fills DIST_LGD of a00_common_db/district_info.csv from LGD_Sheet(F).xlsx (Module 1)
├── resources/as20.docx             # Schedule 2.0 print template (copied from test-data/06_…)
├── resources/krishi_soft.ico       # app / shortcut icon
├── resources/cotton_estimate_template.xlsx  # layout of the cotton workbook (tools/make_cotton_template.py)
├── resources/status_report_model.json.gz   # 7.2 / 7.3: formulas of the NSO report workbooks (tools/make_status_report_model.py)
├── resources/status_tables_template.xlsx    # 7.2: layout of Tables.xlsx
├── resources/status_annexures_template.xlsx # 7.3: layout of Annexures.xlsx
├── Import_MasterList/              # INPUT drop folder for Module 1 (*.xlsx, *.xls, *.csv)
│   └── _Processed/<YYYY-MM-DD_HHMMSS>/…   # files already imported (moved here, not imported again)
├── Import_Schedules/               # INPUT drop folder for Module 2 (*.mdb, *.accdb; Excel later)
│   └── _Processed/<YYYY-MM-DD_HHMMSS>/…   # files already imported
├── artifacts/                      # ALL app-generated data (git-ignored except a00_common_db)
│   ├── a00_common_db/              #   crop_info.csv, district_info.csv, state_info.csv (auto-built, editable), lgd_villages.csv.gz
│   ├── a01_MasterList_db/<State>/ML_<YYYY-YY>.csv
│   ├── a02_imported_Schedules/<State>/<YYYY-YY>/Sch20RC7.csv, Sch20Block*.csv
│   ├── a03_Control_Register/<State>/<YYYY-YY>/CR_RC7.csv, <Season Nm>_<Sample>_CR.csv, <Season Nm>_<Sample>_CropWise_CR.csv
│   ├── a04_NR/<State>/<YYYY-YY>/<YYYY-MM-DD>/Central_NR_<crop>.csv, State_NR_<crop>.csv   (all seasons; per crop)
│   │                                        └── Season_<code>/Central_NR_<crop>.csv, State_NR_<crop>.csv   (one season)
│   ├── a05_Schedule_print/<State>/<YYYY-YY>/<UID>.docx, edit_log.csv
│   ├── a06_1_Validation/<State>/<YYYY-YY>/validated/…, validation_failed.csv, done_log.csv
│   ├── a06_2_Estimates/<State>/<YYYY-YY>/<Season Name>/<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx,
│   │                                   All_Est_Values.csv, CropWise_District_Area.csv, All_Crops.csv
│   ├── a07_Status_Report/<State>/<YYYY-YY>/<Season Name>/RC7.csv (7.1), Tables.xlsx (7.2),
│   │                                   Annexures.xlsx (7.3), Charts.xlsx (7.4), Annex_XVI.csv,
│   │                                   Annex_XVII.csv, Annex_XVIII.csv (7.3: values typed on the page)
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
| `[folders]` | `import_masterlist, import_schedules, processed, artifacts, resources, logs` | top-level folders; relative paths resolve against the folder holding `config.toml`; absolute paths are allowed (e.g. a shared drive). `processed` = the sub-folder of each drop folder that imported files are moved to (F37) |
| `[artifacts]` | `common_db, masterlist_db, imported_schedules, control_register, nr, schedule_print, validation, estimates, status_report, run_reports` | sub-folders of `artifacts` |
| `[files]` | `crop_info, ml_errors, lgd_villages, district_info, state_info, masterlist ({year}; {state} optional), control_register, cr_ro ({season},{sample}), cr_crop ({season},{sample}), central_nr ({crop}), state_nr ({crop}), nr_season_dir ({season}), validated_dir, validation_failed, ignored_errors, all_est_values, district_area, crop_workbook ({crop_cd},{season_name},{crop_nm}), crop_pdf ({crop_cd},{season_name},{crop_nm}), all_crops, rc7_out, tables_xlsx, annexures_xlsx, annex_xvi_csv, annex_xvii_csv, annex_xviii_csv, charts_xlsx, status_model, status_tables_template, status_annexures_template, edit_log, schedule_docx ({uid}), schedule_template, cotton_template, app_log, done_log` | file names / patterns |
| `[artifacts_renamed]` | earlier folder name = `[artifacts]` key (`a06_validation`, `a07_Estimates`, `a08_Generated_RC7`) | folders of an earlier name moved to the current one at start-up (`paths.migrate_renamed_folders`, F50) |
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
4. **Registry-driven navigation**: `modules/registry.py` holds `ModuleSpec(key, title, page, parent)`;
   the left pane and routing are generated from it. Adding a module = package + one registry line.
   Sub-modules (6.1 …) have `parent = "6"`; the heading (`page=None`) opens its first sub-module. A page
   may define `on_show()` (called each time it is opened). Module 1 is not in the registry: it is on the Home
   page (F45).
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
| `district_info.csv` | `STATE, STATE_SHORT, STATE_NM, STATE_HNM, RO, RO_NM, RO_HNM, SRO, SRO_NM, SRO_HNM, DIST, DIST_NM, DIST_HNM, DIST_LGD` | One row per **STATE + DIST** (2-digit). Columns (owner, 2026-12-02, F42) taken from the Master List columns `STATE, SHORTSTATE, STATENAME, HSTATENAME, ROCODE, RONAME, HRONAME, SROCODE, SRONAME, HSRONAME, DISTRICT, DISTRICTNAME, HDISTRICTNAME` (`lookups.DISTRICT_INFO_FROM_ML`). **Built by `python tools/make_district_info.py`** from every Master List workbook in `Import_MasterList/` (sub-folders and `_Processed/` included; STATE from EXPTID when a sheet has none): each value is the most used one (`lookups.district_rows`; spellings differing only in case/spaces count as one) — state columns over the whole state, RO / SRO names over every row of that RO / SRO code, RO, SRO codes and district names over the district's rows, so a state, RO or SRO is spelt one way on every row; the tool lists every value seen spelt differently (84 on this installation, e.g. RO 291 BENGALURU / BANGALORE, district 29/03 VIJAYAPURA / BIJAPUR). A district in no Master List keeps its present row; a DIST_LGD typed in the file stays when the LGD sheet has none. **`DIST_LGD`** = district LGD code, filled by the same run through `tools/add_district_lgd.py` from the owner's `test-data/09_From_Karan/LGD Codes/LGD_Sheet(F).xlsx` (sheet *Final*, `DISTRICT_LGD` on its STATE + DISTRICT = STATE + DIST; 623 of the 624 districts — 33/30 KANYAKUMARI is not in the sheet) (F41); Module 1 reads it on every import. **Extended automatically by Module 1**: a new district is appended with the same columns chosen from the Master Lists of that import (a WARNING per value spelt differently) and a blank DIST_LGD (type it in, or re-run a tool). Owner's edits kept. **Module 1 rejects Master List rows whose district columns differ from this file (F43)** — correct
the file (or the Master List) to let them in. A file of the earlier layout (`STATENAME, DISTRICT, …`) is not touched by Module 1 — an ERROR asks to rebuild it with the tool. |
| `state_info.csv` | `STATE` (2-digit), `STATENAME`, `SHORTSTATE`, `HOME_ORDER` | **created automatically** by Module 1: a new state code is added with the most common `STATENAME` of its Master List (title-cased) and the next `HOME_ORDER`. Edit it to rename a state or reorder the 24 Home tiles. `STATENAME` is the **only** name used for `<State name>` folders. |

### 4.5 Repositories — `core/repo.py`
- `masterlist_years()`, `states_with_masterlist(year)`, `load_masterlist(state, year)`.
- `schedule_table_file(state, year, table, stage="imported"|"validated")`, `load_table()`, `load_rc7()`,
  `load_all_tables()`; `save(df, path)` writes atomically and clears the cache entry.

### 4.6 Shared schedule rules — `core/schedule_rules.py`
Ported from `c04_datavalidation.after_edit()`; used by Module 5 (edit) and Module 6.1 (checks):
- crop `3000`/`2400`: `QTYG = WEIGHT`, `QTYP = NETWEIGHT`
- crop `2000` in state `21`: `NETWEIGHT = QTYP = WEIGHT × 10 / (L1 + L2) × 1000`
- other crops: `QTYG = WEIGHT`, `NETWEIGHT = QTYP = WEIGHT × 1000`
- `NETWEIGHT → QTYP`, `CROPCOND → CROPCON`, `AFF → AFFECT` = **first** code of AFF (`'4,9' → '4'`, F21)
- numbers compare with a tolerance (`6.175000000000001` = `6.175`, F22)

---

## 5. App flow & UI

```
Home ─(Year ▼)──────────────────────────────────────────────┐
  [ Import Master List ] [ Edit Districts ] [ Edit Crops ]     │  Module 1.1 · 1.2 · 1.3 (F45)
  4 × 6 grid of state tiles (enabled if ML exists for Year) ──┼─► State workspace
                                                              │
State workspace                                               │
  top bar:  ⟵ Home   Year ▼   State ▼   (changeable on every page)
  left pane: 2 Import Schedules · 3 Control Register · 4 Generate NR · 5 View/Edit ·
             6 Crop Estimates (6.1 Validate Schedules · 6.2 Prepare Estimate · 6.3 Information
             Accompanying · 6.4 T-test · 6.5 Confidential Sheet) · 7 Status Report (7.1 RC7 Preparation ·
             7.2 Tables · 7.3 Annexures · 7.4 Charts)                                   (F49)
  status bar: current task + progress bar
```

- **Home** (`ui/home.py`)
  - *Year* dropdown: values = `repo.masterlist_years()`; disabled with "No Master List imported yet" when empty.
  - Right of the Year card, **three boxes side by side** for Module 1 (owner, 2026-12-02, F45). No description
    text; every top box (the Year card too) is only as wide as its title and buttons — packed left, no stretching —
    and all are as high as the Year card (`home._box`; owner, 2026-12-03, F46):
    - **Import Master List** (1.1): tile *Import Master List* → runs the import in the background, then a report
      window; if there are errors it is headed in red **"Master List has errors"**. Refreshes years and tiles.
      *Open input folder* beside the tile, and under it **Delete Master List…** (owner, 2026-12-04, F47): a window
      with a tick box per state having a Master List for the chosen Year (*Select All* / *Clear All*) → *Delete N
      Master List(s)* → asked once more (state names listed, "cannot be undone") → `service.delete_master_lists`
      deletes those `<State>/ML_<Year>.csv` files only (an emptied state folder too); schedules, validation,
      estimates and reports stay. Home, the Year list and the tiles are refreshed; disabled when no state has one.
    - **Edit Districts** (1.2) and **Edit Crops** (1.3): their tile opens the editor in a window of its own
      (`page_edit.open_editor`; one window per editor — a second click brings it to the front, its state list read
      again).
  - **Two cards above the state tiles** (owner, 2026-12-04, F47; `service.masterlist_counts(year)`):
    **`x/y` states with ML** — y = states in `state_info.csv`, x = states with a Master List for the chosen Year;
    **`z` experiments** — rows of every Master List imported so far (all states, all years). Refreshed with the
    tiles (after an import or a delete).
  - 24 state tiles = first 24 rows of `state_info.csv` by `HOME_ORDER`; a tile is clickable only if
    `<State>/ML_<Year>.csv` exists. Clicking opens the workspace for that state.
  - The tile grid takes **70 % of the width and of the height** left for it, **aligned to the top and left** under the *Select a State* heading (`home.TILE_AREA`; owner, 2026-12-01); a long
    state name **wraps inside its tile** ("Jammu & / Kashmir") and the tiles' font is the **largest bold size
    (16 → 7 pt) at which every name fits** its tile (`home.fit_tile_font`, re-done when the window is resized).
    Fonts are in points, so the size follows the Windows scaling, the screen resolution and the window size (F40).
- **Workspace** (`ui/main_window.py`): State dropdown lists only states with a Master List for the
  chosen year; changing Year/State calls `refresh()` on every open module page.
- One main window; Home and Workspace are frames swapped with `tkraise()`; the Schedule view in
  M5 is a frame inside the M5 page (Back returns to the search results).
- **Open input folder** (Home: `Import_MasterList/`, Module 2: `Import_Schedules/`) creates the folder when it
  does not exist yet, then opens it (`components.open_folder(path, create=True)`). Files already imported are in its
  `_Processed/` sub-folder (F37).
- **Pages show no description text** (owner, 2026-12-04, F47): only the page title; `ModulePage.subtitle` stays
  in the code as documentation.
- **Saved results are shown, not rebuilt** (F39): on arrival and when a season is chosen, 7.1 shows the season's
  `RC7.csv`, and 7.2 – 7.4 say when their workbook was saved (with
  *Open file*); the tile / Generate button always builds them again from the latest data. Module 2 shows the
  schedules already imported; Module 3 **no longer** shows its saved register on arrival (F47) — it is built on the
  page by its tiles.
- **Done crops are not offered again** (F47, `core/done_log.py`): Module 6.1 and 6.2 – 6.5 record, per crop and
  per season + sample(s) (6.4, 6.5: season), a fingerprint (MD5) of the step's input rows — write times
  (`TIMESTAMP, UPDATED_ON, IGNORED_ON, DONE_ON, PREPARED_ON`) left out, rows and columns sorted — and the output
  file and sheets written, in `done_log.csv` (`STEP, SEASON, SAMPLES, CROP, SIGNATURE, OUTPUT, SHEETS, DONE_ON`;
  one row per key). A crop counts as done while the fingerprint of its current inputs is the same **and** its
  output file with those sheets is still there. Module 6.1 hides done crops (listed in a note); 6.x show them
  greyed with *✓ done*, not tickable (`TickGrid.set_locked`; *Select All* skips them; a ticked crop that becomes
  done can still be unticked and Submit then refuses it with a message).

### 5.2 Screen size and Windows scaling — `ui/scaling.py`, `ui/scroll.py`

The pages are laid out for **1280 × 720 pixels at 100 % Windows scaling**. On other PCs the window used to run off
the screen (fixed pixel sizes, a 1080 × 700 minimum size, text in points growing with the scaling while the rest
did not). Now (finding F28):

1. **One scale factor** chosen at start-up (`scaling.setup`): Windows scaling (dpi / 96) × *fit*, where *fit* =
   min(1, screen work area without the taskbar ÷ 1280 × 720 at that scaling), never below 0.75. It sets
   `tk scaling` (all fonts, in points) and `px()` converts the design pixel sizes (paddings of the theme, of cards
   and pages, banner heights and drawing, table row height = font line height + 8, column margins, tick-box and
   radio-button sizes, text wrap widths). So the window looks the same — only larger or smaller — at 100 / 125 /
   150 / 175 % and from 1366 × 768 to 4K screens. `KRISHI_SCALE=0.9` (environment) forces a factor.
2. **Pages scroll when they do not fit** (`FitScroll`): every module page, the Home page and the module list sit in
   a holder that fills the window when there is room (tables grow) and keeps the page's own size, with scroll
   bars, when there is not. One mouse-wheel handler scrolls the nearest scrollable area under the pointer
   (tables and drop-downs scroll themselves; *Shift* + wheel scrolls sideways).
3. **A wide table scrolls inside its own box** (`ui/table.DataFrameTable`, F40): the table asks its page for at
   most 480 design pixels of width (`REQ_W`) — it still fills the room the page gives it — and shows the remaining
   columns with its own horizontal scroll bar, so a table with many columns (Module 2's report, 6.2's BD / reports,
   7.1's RC7) never makes the page wider than the window. The 6.2 Area Sheet and the 6.3 form scroll in their own
   frame (`ScrollFrame`).
4. The window opens maximised; its normal size and every dialog (report window) are limited to the screen's work
   area (`fit_geometry`); minimum size 720 × 460 design pixels. dpi awareness: Windows 8.1+ API, with the
   Vista / 7 one as fallback (no blurry bitmap stretching).

Checked by screenshots at factor 0.85 (1024 × 600 window), 1.0 (1100 × 650) and 1.37 (150 % on a 1920 × 1080
screen): nothing is cut off; pages that are wider or taller than the window scroll.

### 5.1 Look & feel — `ui/theme.py`

| Element | Style |
|---|---|
| Theme (F47) | **glossy / glass on an agricultural pastel palette** (owner, 2026-12-04): sage-mist background `#EEF5EC`, frosted surfaces `#FBFDF9`, pastel leaf `#4E9A66` / deep field green `#2C5E3D`, pastel wheat `#EDC36B`, soft sky, clay `#F5D3CC`, soil brown `#86664B` |
| Glass & gloss | rounded images made pixel by pixel in `theme._rounded` (anti-aliased corners, no image files): **cards** = frosted glass with a light upper sheen and a soft shadow (`Glass.card` behind `Card.TFrame`); **buttons** = glossy capsules with a lighter upper band (`Gloss.leaf` tiles, `Gloss.glass` plain buttons, `Gloss.wheat` Submit / Home, `Gloss.clay` *Delete*, `Gloss.tile` state tiles), each with hover / pressed / disabled images, 9-slice so any size stays sharp. **Quick response (F48)**: the gloss band and rounded rim sit in the image's fixed borders, the stretched middle is one flat 256-px block (Tk repeats the middle slice to stretch, so a tiny middle meant thousands of draws per repaint), images built row by row; element minimum size = its borders |
| Banner | `FieldBanner` canvas: pastel sky gradient, sun, rolling pastel hills, furrows, wheat stalks, leaf logo; on Home the title sits on a frosted glass panel (Home: tall; workspace: compact with *State · Year*) |
| Navigation | pastel sage sidebar (flat items, current module in leaf green), wheat line; wheat *Home* button on a pale-wheat toolbar |
| Actions | big glossy leaf tile buttons; glossy wheat *Submit*; glass state tiles with wheat hover, greyed when disabled; red-pastel *Delete* |
| Cards | Home: Year card, the three Module 1 boxes and the *states with ML* / *experiments* stat cards (big value + caption) |
| Tables | pastel green headings, striped rows, selected row light green, editable cells pale green, edited cells gold; column widths measured from the font |
| Messages | red banner for errors, green banner for success; green status bar with gold progress (shown only while busy) |
| Other | Segoe UI fonts, generated leaf window icon, Windows DPI awareness (sharp text); window opens maximised; one scale factor for every screen (§5.2) |

Artwork is drawn on Tk canvases — no image files, and no emoji (Tk 8.6 cannot draw characters
outside the Basic Multilingual Plane reliably).

---

## 6. Modules

Each module section: **Purpose · UI · Input · Process · Output · Code**.

### Module 1 — Master List  `m01_master_list/`

Owner, 2026-12-02 (F44, F45): Module 1 has three sub-modules, all on the **Home page** as three boxes side by side
(§5) — not in the state workspace, which starts at Module 2 as before. None needs a State.

#### Sub-module 1.1 — Import Master List  (`reader.py`, `checks.py`, `service.py`; UI `ui/home.py`)

**Purpose** Import Master Lists received from states into the app database.
**UI** Home box *Import Master List* → progress bar (background thread) → report window with tabs *Errors &
warnings*, *Sheets read* (file, sheet, rows read / imported / not imported) and *Saved* (state, year, new / updated /
unchanged rows). If anything was rejected the window is headed in red **"Master List has errors"**; the lines
(`LEVEL, FILE, SHEET, ROW, YEAR, ERROR`) are also saved as `artifacts/z99_logs/<timestamp>_masterlist_errors.csv`.
**Input** Every `*.xlsx / *.xls / *.csv` in `Import_MasterList/` (recursive, without its `_Processed/` sub-folder).
Samples: `test-data/01_Master List/`. *Open input folder* creates `Import_MasterList/` when it does not exist.
**After the import every file that was read** (it had a sheet with a Master List header) **is moved to
`Import_MasterList/_Processed/<YYYY-MM-DD_HHMMSS>/`** keeping its sub-folders (`core/inbox.py`, F37), so the same file
is not imported again; a file that could not be read (no year in its name, unreadable, no header) stays for the
user to fix. A file open in Excel cannot be moved: a warning names it. `.xlsx` cells are read as Excel shows them
(number formats applied, so a code `5` formatted `00` is read `05`).

**Process** (`reader.py` → `service.py`)
1. **Read every sheet** of every workbook. For each sheet, find the header row in the first 10 rows
   (row containing `YEAR`, `SEASONCODE`, `CROPCODE` after normalising); skip sheets without one
   (pivot/summary sheets).
2. **Normalise headers**: keep the part before `/` (bilingual headers such as `STATE /राज्य संकेतांक`,
   Punjab & Haryana Kharif), remove spaces, upper-case, alias `PRITID→PRTID`, blank header after
   `SEASONNAME → HSEASONNAME`. An optional **`DIST_LGD`** column is read too (aliases `DISTRICT_LGD`, `DISTLGD`,
   `DISTRICTLGD`; F43).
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
   likewise `district_info.csv` (`add_missing_districts()`, tab *district_info.csv — added*; every column of a
   new district from the Master Lists, §4.4).
   **No duplicate rows**: both files are kept at one row per key (crop: STATE + SEASON + CROPCODE;
   district: STATE + DIST; `1` = `01`). A repeated key already in the file is removed — the first
   row is kept — and each removed row is listed as a WARNING. Existing rows are otherwise never changed.
   **Derived columns**: `UID` (§4.3), `CROP_CD` (§4.2), `CROP_NM` (lookup in `crop_info.csv` on
   `STATE + SEASONCODE + CROPCODE`; no match → row is still imported with blank `CROP_NM` and a
   warning line in the error panel), `TIMESTAMP` (`YYYY-MM-DD HH:MM:SS`), **`DIST_LGD`** = the district LGD
   code of `district_info.csv` for the row's STATE + DISTRICT = its STATE + DIST (`lookups.district_lgd()`, F41);
   **a row without one in its file gets it from there** (F43); where district_info.csv has no code the row's own is
   kept, else blank — one WARNING per state names those districts. Filled for every row of the saved file, old rows
   too.
   **District columns must match `district_info.csv`** (owner, 2026-12-02, F43; `service.district_mismatches`,
   after district_info.csv got the new districts of this import): the row's district is the one with its
   `DIST_LGD` (when the row has a code that exactly one district has — then `STATE` and `DISTRICT` are compared as
   well), else the one with its STATE + DISTRICT (then the row's `DIST_LGD`, if any, must equal the district's code
   when it has one). Compared: `SHORTSTATE, STATENAME, HSTATENAME, ROCODE, RONAME, HRONAME, SROCODE, SRONAME,
   HSRONAME, DISTRICTNAME, HDISTRICTNAME` with `STATE_SHORT … DIST_HNM`. Names compare with `codes.name_key` —
   letter case, spaces, invisible characters (zero-width joiner) and the Unicode form of Hindi letters (nukta) are
   ignored; codes ignore leading zeros; a blank cell is not compared (the checks below report blanks). **A row with
   any difference is not imported**; each differing cell is an ERROR in `Import_ML_errors.csv` (`COLUMN, VALUE`,
   PROBLEM `"RONAME 'MADRAS' does not match district_info.csv ('CHENNAI' for STATE 33 DISTRICT 01) — row not
   imported"`) and the report says how many rows were left out. A row of an earlier import with the same UID stays
   in the Master List as it was. On the 41 workbooks of this installation the rule leaves out 3,576 of 88,476 rows
   (4 %), Karnataka 1,634 of 4,838 — older / newer names in some files (BANGALORE / BENGALURU, GULBARGA /
   KALABURGI, FAIZABAD / AYODHYA, GANGANAGAR / SRI GANGANAGAR …) and districts 03/06, 03/20 under another SRO.
6. **Reject** rows with a blank or non-numeric UID component (e.g. `STATE='e'` from a malformed
   EXPTID in the Karnataka Kharif file) — one error line per row.
7. **De-duplicate by UID**: the same rows appear on several sheets/files (e.g. `Sheet1` + `FINAL`,
   `…Zaid.xlsx` + `…Zaid_updated.xlsx`); the row from the most recently modified file wins.
8. **Split** by `STATE` (→ `STATENAME` from `state_info.csv`; unknown codes are added to it) and `YEAR` label, and **upsert by UID**
   into the existing CSV: unchanged rows keep their original `TIMESTAMP`, new/changed rows get the
   current one. Re-import is idempotent (the files themselves move to `_Processed/`, F37). `VILL_LGD` / `VILL_NM`
   (filled by Module 2) are kept for every UID already in the file; they and `DIST_LGD` do not count as a change.
9. **Master List checks** (`checks.py`, the rules of `test-data/10_ML_checks/masterlist_checks.py`), on all sheets
   of one file together — exact repeats of a row are checked once:

| Check | Rule |
|---|---|
| Columns | the 26 columns YEAR … STATUS (any letter case / order); a missing column is **one** line, not one per row; an `EXPTID` column must equal SAMPLE+STATE+DISTRICT+SELORDER+CROPCODE+EXPT |
| Blank | every cell filled except STATUS; STATUS must be blank |
| Codes | exact digits: SEASONCODE 1 (1–6), SAMPLE 1 (1 / 2), STATE 2, ROCODE 3, SROCODE 4, DISTRICT 2, SELORDER 2 (01–25), EXPT 1 (1 / 2), CROPCODE 4 |
| YEAR | like `2025-26` (second year follows the first), one year per file; one state per file |
| Code ↔ name | each code has one name (English, Hindi, SHORTSTATE; case ignored) and a name is not used for two codes (crop names per season); SAMPLENAME CENTRAL for 1, STATE for 2 |
| Hierarchy | RO code starts with the STATE code, SRO code with its RO code; a district is under one SRO; a crop is in one season |
| Exp-ID | unique; every village + crop has experiments 1 and 2 |
| Language | H… columns in Hindi (Devanagari), the others without Hindi letters; SHORTSTATE 2 capitals |

   **The checks report, they do not reject** (finding F24): the rows are imported as before (only rows without a
   usable UID, and rows whose district columns differ from `district_info.csv` (step 5), are left out). Every error of the import — these checks and the import's own (wrong year, bad UID
   part …) — is written to **`Import_ML_errors.csv`** next to that state's Master Lists (`STATE, YEAR, FILE,
   SHEET, ROW, COLUMN, VALUE, PROBLEM, CHECKED_ON`; a re-import replaces the lines of that state + year, other
   years stay); a file whose state cannot be found goes to `a01_MasterList_db/Import_ML_errors.csv`. The lines
   also appear in the report window. Sample: Tamil Nadu 28 lines (district names spelt two ways, e.g. district
   06 THIRUVANNAMALAI / TIRUVANNAMALAI), Puducherry 60 (RO 332 does not start with state 34).

**Output** `artifacts/a01_MasterList_db/<State>/ML_<YYYY-YY>.csv` (e.g. `Tamil Nadu/ML_2025-26.csv`; the state
is the folder name)
— all Master List columns + `UID, CROP_CD, CROP_NM, TIMESTAMP, DIST_LGD, VILL_LGD, VILL_NM` — **the last three in
this order** (owner, 2026-12-02); `VILL_LGD`, `VILL_NM` blank until Module 2 fills them; `artifacts/a01_MasterList_db/<State>/Import_ML_errors.csv`; import report in `z99_logs/`.

#### Sub-module 1.2 — Edit Districts  (`edit_info.py`, `page_edit.DistrictsPage`)

**Input / output** `artifacts/a00_common_db/district_info.csv` (§4.4).
**UI** Home box *Edit Districts* → its own window. *State code* dropdown (codes of state_info.csv, district_info.csv and crop_info.csv, shown `33 — Tamil Nadu`)
→ **Submit** (enabled once a state is picked) → the state's rows (all columns + TIMESTAMP, by DIST). Picking a row
puts it in the form below; **Add new row** starts a blank row of the state (STATE, STATE_SHORT / STATE_NM /
STATE_HNM taken from its other rows). Editable: `RO, RO_NM, RO_HNM, SRO, SRO_NM, SRO_HNM, DIST_NM, DIST_HNM`; for a
new row also `DIST` and `DIST_LGD` (and the state columns when the state has no row yet); for a row without a
DIST_LGD (33/30 KANYAKUMARI) also `DIST_LGD` — read-only fields are shaded. **Save** is enabled only while no
field is blank (the page names the blank ones).
**Save** (`edit_info.save_district`): DIST and DIST_LGD must be numbers; the row must not repeat **DIST_LGD** or
**STATE + DIST** (`5` = `05`) of any other row of the **whole file** — else the problems are shown in red under the
form and nothing is written. Otherwise the row is written in place (a new row at the end) with **TIMESTAMP**
(`YYYY-MM-DD HH:MM:SS`, column added at the end of the file when missing); other rows, column names and order are
kept. If the file changed since the rows were shown (the row is no longer there) the page asks to press Submit
again. **Delete rows** (owner, 2026-12-04, F47): the table takes several rows (Ctrl / Shift + click); *Delete
selected rows* (red) → asked once → `edit_info.delete_districts(rows)` removes them from the file (key STATE + DIST
+ DIST_LGD) — nothing is deleted when one of them moved since it was shown (Submit again); with several rows
selected the form is cleared (one row is edited at a time). Rows with a TIMESTAMP are kept as they are by `tools/make_district_info.py` and their DIST_LGD by
`tools/add_district_lgd.py`. ❓ Four rows of this installation share a DIST_LGD (05/01 and 05/15 UTTARKASHI 57;
05/11 NAINITAL(PLAINS) and 05/14 NAINITAL(HILLS) 51 — one LGD district split in two NSO districts), so the rule
refuses to save them until one code changes (owner to decide).

#### Sub-module 1.3 — Edit Crops  (`edit_info.py`, `page_edit.CropsPage`)

**Input / output** `artifacts/a00_common_db/crop_info.csv` (§4.4).
**UI** Home box *Edit Crops* → its own window, as 1.2 with a second dropdown (owner, 2026-12-03, F46): *State code*
→ *Season* (the state's seasons in crop_info.csv and in its Master Lists — so a season without crops can get its
first —, shown `1 — KHARIF` with the newest Master List's SEASONNAME; `edit_info.season_choices`) → **Submit**
(enabled once both are picked) → the crops of that state and season (by CROPCODE); edit a row or **Add new row**
(SEASON filled with the chosen season, still editable).
Editable: `SEASON, CROPCODE, CROPNAME, CROP_CD, CROP_NM, MAX_WEIGHT, DRIAGE_RATIO, RECOVERY_RATIO,
CONVERSION_FACTOR` (STATE fixed). **Save** is enabled only while CROPCODE is filled.
**Save** (`edit_info.save_crop`): SEASON, CROPCODE, CROP_CD, MAX_WEIGHT and the ratios must be numbers when
filled; SEASON is written without leading zeros, CROPCODE with 4 digits. The row must not repeat **STATE + SEASON +
CROPCODE + CROPNAME + CROP_CD + CROP_NM** of another row of the whole file (codes ignoring leading zeros, names with
`codes.name_key`) — else the problems are shown and nothing is written; otherwise written with TIMESTAMP as in 1.2.
Note: the app looks crops up by STATE + SEASON + CROPCODE (`lookups.load_crop_info`); two rows with that key but
another name pass this check and are then both treated as unknown until one is removed (error in Module 1.1's
report). **Delete rows** as in 1.2 (`edit_info.delete_crops`, F47).

### Module 2 — Import Schedules  `m02_import_schedules/`

**Purpose** Import Schedule 2.0 data: one `Sch20RC7` row per schedule plus its block-wise rows.
**UI** Workspace → Module 2 page → tile *Import Schedules* → report per file/table/state/year. *Open input folder*
creates `Import_Schedules/` when it does not exist. **On arrival** (and after each import, or a change of State /
Year) the page shows the schedules already imported for the State + Year — `Sch20RC7.csv`, newest import first,
with their number and the last import time (`service.imported_schedules`, `last_import`; owner, 2026-12-04, F47).
**Input** `Import_Schedules/*.mdb` (sample `test-data/02_ics/NSSAS2025.mdb`; recursive, without `_Processed/`); Excel = later (`excel_reader.py` stub raising `NotImplementedError`).
**After the import** a file whose schedules were **all saved** is moved to `Import_Schedules/_Processed/<YYYY-MM-DD_HHMMSS>/`
(F37); a file that could not be read, or with schedules of a state / year that has no Master List yet (not imported,
step 6), stays so it can be imported once the Master List is there. The page shows the number of files waiting on its
own line under the tile (a long path wraps).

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
8. **Village in the Master List** (`fill_villages`, after every import, for each state + year imported; finding F25):
   `VILL_NM` = Block 1 `ORGVILL` (the original village, when the plot was substituted) else `SURVVILL`, by UID;
   `VILL_LGD` = the village's LGD code from `artifacts/a00_common_db/lgd_villages.csv.gz` when the name is found
   **exactly once** in the same state + district (names compared in capitals, dots and double spaces ignored);
   otherwise blank. Report tab *Village names in the Master List* (experiments, names, LGD codes found).
   `lgd_villages.csv.gz` (≈ 670,000 villages, 4 MB) is made once by `python tools/make_lgd_villages.py` from the
   owner's `test-data/08_LGD_Vill_From_Rajnish/DGCES–NSO All State Mapping.xlsx` (NSO state + district code,
   village name, village LGD code). Sample: Tamil Nadu 1,879 of 1,980 experiments get a name (101 have no
   schedule yet), 618 an LGD code; Puducherry 30 / 8.

**Output** `artifacts/a02_imported_Schedules/<State>/<YYYY-YY>/Sch20RC7.csv` and
`Sch20Block1.csv … Sch20Block12.csv` — original columns + `UID, TIMESTAMP` (+`CROPCODE` in RC7); `VILL_NM`,
`VILL_LGD` of the Master List CSV.

### Module 3 — Control Register  `m03_control_register/`

**Purpose** Planned / Received / Harvested / Missed / Lost / Rejected / NR counts for Central and State samples.
**UI** (F47: the register saved before is **not** shown on arrival or when a season is picked — the page says
to click a tile, which builds it from the latest schedules; *Open folder* always enabled, creates the folder.)
**Season** radio buttons (the Module 6.1 selection panel, Season card only; the seasons present in the state's
Master List, shown as `SEASONCODE · SEASONNAME`, e.g. `1 · KHARIF`, `4 · RABI`; **the first season is selected when
the page opens**) + two tiles,
each showing two tables **for the selected season only** — **Central on the left, State on the right**
(side-by-side panes, divider centred, draggable; columns fit the pane width; code and name shown in
one column, e.g. `331 COIMBATORE`, `0311 JOWAR_UI`):
- *Control Register (CR)* — Central by Regional Office (+ TOTAL), State as one total row.
- *Crop-Wise CR* — Central and State **by crop** (`CROPCODE`, `CROPNAME` + the same
  measures, TOTAL row last; name = Master List CROPNAME so `JOWAR_UI` / `JOWAR_IR` stay apart).

A tile click always rebuilds the register (picks up new imports). Changing the season re-filters the
current view instantly. **On arrival, on a Year / State change and on a season change before any tile click, the
tables saved for that season are shown** (`service.load_saved`: *Control Register (CR)* files, else *Crop-Wise CR*),
with the date they were saved — no rebuild (F39); nothing saved → empty tables. + *Open folder*.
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
| Harvest% | Harvested × 100 / Plan, 2 decimals (`91.72`; blank when Plan = 0) — the column just after Harvested, on screen and in the CSVs, every row incl. TOTAL |

3. **Season filter**: summaries use only rows whose Master List `SEASONCODE` equals the selected
   season (leading zeros ignored) — `seasons()`, `for_season()`; `ControlRegister.central(season)` /
   `.state(season)` (by RO) and `.central_by_crop(season)` / `.state_by_crop(season)` (`crop_summary()`).
4. **Central** = rows with `SAMPLE == 1`, grouped by `ROCODE, RONAME`; **State** = `SAMPLE == 2`, one total.
   The filter uses the Master List's `SAMPLE`, not RC7's `ST`, because `ST` is blank for unreceived
   schedules and they must still count in *Plan* and *NR* (finding F4).

**Output** `artifacts/a03_Control_Register/<State>/<YYYY-YY>/CR_RC7.csv` (the joined table, **all
seasons** — Module 4 uses it) and, in the same folder (*Open folder*), the tables of the clicked tile **for the
season selected on screen only, one file per sample** (`save_tables`, finding F29): *Control Register (CR)* →
`<Season Nm>_<Sample>_CR.csv`, *Crop-Wise CR* → `<Season Nm>_<Sample>_CropWise_CR.csv` (e.g.
`KHARIF_Central_CR.csv`, `KHARIF_State_CR.csv`, `RABI_Central_CropWise_CR.csv`; Season Nm = Master List
`SEASONNAME`, the code when blank; names from `[files] cr_ro / cr_crop`). Each file holds one screen table with
the same rows (TOTAL included), code and name in separate columns. The saved names are shown under the tiles. Sample: Tamil Nadu Central Kharif 640 planned / 631 received, Rabi 560 / 539.

### Module 4 — Generate NR  `m04_nr/`

**Purpose** Lists of non-received schedules.
**UI** the Module 6.1 selection panel without Sample: **Season** radio buttons (every `SEASONCODE · SEASONNAME` of
the state's Master List, then *All seasons* last; **the first season is selected when the page opens**) +
**Crop(s)** tick boxes (the season's crops from the Master List, `CROP_CD - CROP_NM`, *Select All* / *Clear All*
above them; **at least one crop must be ticked** — *Select All* for every crop; none ticked on arrival) + tile
*Generate NR* (with *Open NR folder* under it) → both lists on screen, captioned with the season and crops + the
**Open folder** button
(`os.startfile`). Changing the season reloads the crop list and clears the lists until *Generate NR* is clicked
again.
**Input** Same as Module 3 (calls `m03.service.build_cr_rc7()` and refreshes `CR_RC7.csv`, all seasons).

**Process** `generate(state, year, today, season=None, crops=None)`
- Crop filter: `CROP_CD` (2 digits) in the ticked crops (`for_crops`); none = every crop (`crop_options` lists
  them).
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

**Output** `artifacts/a04_NR/<State>/<YYYY-YY>/<YYYY-MM-DD>/` for all seasons; for one season the sub-folder
`Season_<code>/` (name from `[files] nr_season_dir` in config.toml), so season and all-season lists of the same day
do not overwrite each other. **One file per crop and sample, whatever number of crops was ticked** (finding F30):
`Central_NR_<CROP_CD>_<CROP_NM>.csv`, `State_NR_<CROP_CD>_<CROP_NM>.csv` (e.g. `Central_NR_03_JOWAR.csv`; just the
code when the name is unknown; `CROP_CD` taken from `CROPCODE` when the Master List has none; names from
`[files] central_nr / state_nr`). **A list without rows is not saved**, and a file of that crop and sample from an
earlier run the same day is removed, so the folder never shows stale NR. A re-run on the same day overwrites the
files. The screen shows the folder and the number of files saved under the tile. Sample (Tamil Nadu): all 30 central / 70 state =
Kharif 9 / 22 + Rabi 21 / 48.

### Module 5 — View and Edit Schedules  `m05_view_edit/`

**Purpose** Find a schedule, view all its blocks, edit Block 5.1 / 9.1, export to Word.
**UI**
- *Search page*: optional fields Season (`SESON`→`SEASONCODE`), Sample (`ST`→`SAMPLE`), Crop code
  (4-digit), District (`DIST`→`DISTRICT`), Village (`VILL`→`SELORDER`) + **Submit**.
  Comparison is zero-insensitive (`01` = `1`). Results = filtered Master List rows in a single-select
  `DataFrameTable` (Treeview, `selectmode="browse"`) with a *Received* column. **View Schedule**
  is enabled once a row is selected. It sits in the page's **fixed footer** under the scrolling area
  (`FitScroll.footer_frame`, `ModulePage.footer()`), left aligned, so it is always fully visible at the bottom
  whatever the Windows scaling, resolution or window size (owner, 2026-12-04, F47; checked at 100 / 125 / 150 %
  in a 1100 × 700 window); the table gives up rows first.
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
  old, new). An edited schedule must be re-validated (Module 6.1).
- `docx_export.py` = port of `test-data/06_Schedule_Print_Copy/c03_viewschedule.py`: keep
  `CODED / M_BLOCK / HEADER / FORMATS`, `build_values()`, `fill_document()`; template path →
  `resources/as20.docx`; input = ML row + blocks of one UID; drop the Word-COM PDF batch (not required).

**Output** `artifacts/a05_Schedule_print/<State>/<YYYY-YY>/<UID>.docx` (+ `edit_log.csv`).

### Module 6 — Crop Estimates  `m06_estimates/`

**Purpose** Validation of the imported schedules, then the yield estimates of a crop and their checks, in five
sub-modules with their own pages: **6.1 Validate Schedules · 6.2 Prepare Estimate · 6.3 Information Accompanying ·
6.4 T-test · 6.5 Confidential Sheet** (6.1 joined on 2026-12-04, F49). The left pane lists them under *6 Crop
Estimates*; clicking 6 (or 6.1) opens 6.1. Each estimate page (6.2 – 6.4) ends with a button to the next one,
which carries the selection over (`app.est_ctx`).

**Reverse engineering** (2026-11-29). `ESTIMATE.accdb` was read through DAO / Access automation on a copy:
65 saved queries, 17 forms, 4 reports (`INTERMEDIATE TABLE`, `variance`, `%se`, `BASIC DATA`) and the
embedded button macros that chain them (form `query` → *NEW ESTIMATE* → form `estimate` → *SAVE AND
NEXT* → form `area estimate` → *NEXT* → the reports). The T-test / Confidential logic comes from the formulas
of the sheets `comb('c)`, `comb('S)`, `pool(p)`, `conf('P)` in `test-data/04_estimate/T-test and Confidential`.
**Check:** `calc.py` was run on the experiments and area sheets stored in the accdb for each of its saved
estimates. 85 of 101 match Access in every district column (village, n, Σy, Σy², Σ(Σy_v)²/n_v, i, yields,
avy·area …). The other 16 differ only because the accdb's experiment table was later appended twice or
edited. Example: State PADDY_KAR 2025-26 = yield 3545, variance 19736, the same numbers as the
single-fold T-test workbook.

**Code** `m06_estimates/`: `selection.py` (pickers + rules), `data.py` (experiments of a selection),
`calc.py` (the Access estimate), `prepare.py` (6.2), `info.py` (6.3), `ttest.py` + `ttest_sheets.py` (6.4),
`confidential.py` (6.5), `store.py` (CSV files), `excel.py` (sheets in .xlsx), `page_*.py` (one page per
sub-module), `page_common.py` (shared Season / Sample / Crop `Picker` — the Module 6.1 selection panel, `ui/selection_panel.py`,
the first season selected when a page opens, its samples and crops not; the selection of the previous sub-module
is applied when its *next* button is used — and
`PageView`, which draws a page's blocks on screen exactly as `excel.py` writes them). Form-style screens (6.2
Area Sheet) use `ui/form_grid.py` — `GridTable` (boxed cells; data-entry cells are white `Entry` boxes,
always editable, one click puts the cursor in) and `ScrollFrame`; their cells are `core/cells.Cell`. A printed
form reproduced box by box (6.3 as IA.pdf, 6.4 as the T-test sheets) is a `core/cells.Form` (boxes on a grid
of columns with given widths, row heights, hidden rows; styles per kind in `core/cells.KIND_STYLE`),
drawn by `FormSheet` and written by `excel.py` with merged cells.

**Excel** (`excel.py`, every workbook of Module 6): each sheet is set for printing — A4, **landscape**, scaling
*Fit All Columns on One Page* (fit to 1 page wide, any number of pages tall). Column widths come from the
values (a long heading wraps instead of widening its column — Variance, % S.E.); on sheets with tables the
header fields are written as "label: value" boxes laid over the columns so they do not widen them. Code
columns (district, O/S, crop, sample, merge dist code …) are written as text, so `05` and `12` are both text and
left aligned. A form sheet (*IA*, *T-test …*) is printed A4 landscape, *Fit Sheet on One Page*; *Confidential* keeps the print
set-up and view of conf('P) (scale 90 %, no margins, centred, Page Break Preview at 85 %).

**Output folder** `artifacts/a06_2_Estimates/<State>/<YYYY-YY>/<Season Name>/` (Season Name = Master List
`SEASONNAME`):

| File | Written by | Content |
|---|---|---|
| `<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx` (`03_KHARIF_JOWAR`) | 6.2 – 6.5 | **one workbook per crop**: `Confidential` (6.5), `IA` (6.3), `T-test Pooled`, `T-test Central`, `T-test State` (6.4) always first in this order, then every 6.2 run: `<page> (<C\|S\|Comb>_<crop code>)` with the pages `Compiled`, `Intermediate`, `%SE`, `Variance`, `Area`, `BD` in this order — C Central, S State, Comb both samples; crop code = the 4-digit code, or `<CROP_CD>00` when several codes are estimated together (`Compiled (C_0311)`, `Area (Comb_0300)`); runs ordered C, S, Comb, then crop code; a run removes its sheets of earlier names (`Compiled Data C_0311`). Every 6.2 sheet shows `sample: Central / State / Combined` (on screen the tabs keep the Access order BD → Compiled Data) |
| `All_Est_Values.csv` | 6.2 | one row per estimate, unique on `STATE, YEAR, SEASON, CROP_CD, SAMPLES, CROPCODES`: `YIELD, VARIANCE, AREA, PLANNED, ANALYSED` (+ `SE, PCT_SE, REJECTED`, ratios, `PREPARED_BY, UPDATED_ON`) |
| `CropWise_District_Area.csv` | 6.2 | the area typed on the area sheet, one row per `CROPCODE + DISTRICT` (saved and fetched on these two only, whatever the sample): `CROPCODE, DISTRICT, DISTRICTNAME, AREA, UPDATED_ON`; CROPCODE as in the sheet names (`0311`, `0300`); CROPCODE and DISTRICT written as Excel text `="0311"` (read back without the `="…"`). Merge dist codes are not kept — the sheet starts without merges |
| `<Crop_cd>_<Season Name>_<Crop_Nm>.pdf` | 6.5 | every sheet of the crop workbook, first to last (*Save Estimate PDF*) |
| `All_Crops.csv` | 6.3 – 6.5 | **one row per crop estimate**, unique on `SEASON_CODE + CROP_CD + SAMPLE` (Central / State / Pooled): `ID` (State_Year_Season_Sample_CropCode, e.g. `33_2025-26_1_3_03`), `STATE_CODE, STATE, YEAR, SEASON_CODE, SEASON, SAMPLE_CODE, SAMPLE, CROP_CD, CROP_NM`; 6.4: `YIELD, PCT_SE, VARIANCE, SE, AREA, PLANNED, ANALYSED, FOLD, T_/SIG_ PREV, CES, CS`; 6.3: `CES_yield, CES_%SE, PREPARED_BY, DUE_DATE, SUBMISSION_DATE, IA_<count>` (IA_PLANNED, IA_ANALYSED, IA_MISSED … IA_OTHERS); `SOURCE, UPDATED_ON`. Each sub-module updates only its own columns of a row |

| `done_log.csv` | 6.2 – 6.5 | (F47, `done.py` over `core/done_log.py`) what each sub-module made for its current inputs — see *Done crops* below |

**Open estimates folder** is always enabled on 6.2 – 6.5 (and cotton); it creates the folder (season folder, or the
year folder before a season is chosen) when missing, then opens it (owner, 2026-12-04, F47).

**Done crops** (owner, 2026-12-04, F47): a crop is greyed *✓ done* and cannot be ticked while what its step made is
there and its inputs did not change:

| Step | Key | Input fingerprint | Output that must be there |
|---|---|---|---|
| 6.2 | season + samples + 4-digit code | the validated experiments of that code and samples (`data.experiments`) | the crop workbook with the run's sheets |
| 6.3 | season + samples + CROP_CD | the crop's `All_Est_Values.csv` rows of the season (6.2 output) | sheet `IA` |
| 6.4 | season + CROP_CD | the same 6.2 rows | sheets `T-test Central / State / Pooled` written |
| 6.5 | season + CROP_CD | the crop's `All_Crops.csv` rows, 6.4 columns (`YIELD … CS, FOLD`) | sheet `Confidential` |

Cotton (run as a whole from 6.2) is not locked. The 6.5 *Generate* button is disabled with a message while a done
crop is chosen.

Ratios **DRIAGE_RATIO, RECOVERY_RATIO, CONVERSION_FACTOR** live in `crop_info.csv` (per STATE + SEASON +
CROPCODE). 6.2 reads them and writes edited values back (`lookups.set_crop_values`; the owner's other
columns are untouched).

#### 6.1 Validate Schedules — `validation.py`, `validation_rules.py`, `page_validation.py`

Moved from Module 6 to the first sub-module of Crop Estimates (owner, 2026-12-04, F49): the same page and logic;
its files are in `artifacts/a06_1_Validation/` (folder renamed from `a06_validation`, F50).

**Purpose** Validations required before estimation.
**UI** The **selection panel** (`ui/selection_panel.py`, finding F31; also used by 6.2 – 6.5 and Modules 3, 4, 7): **Season** (radio
buttons, one), **Sample** (radio buttons, one: Central (1) / State (2)) and **Crop(s)** (tick boxes of that season's
crops, `CROP_CD - CROP_NM`, with *Select All* / *Clear All* above them) from the state's Master List — **the first
season and the first sample are selected when the page opens**, no crop; a season, a sample and at least one crop are
required. Then tile
*Validate Schedules* (with *Open folder* under it) → result banner (checked / passed — incl. "with ignored errors" — / failed),
warnings, table of failures. In the failures table rows can be selected one, several
(Ctrl / Shift + click) or all (*Select all*); *Ignore errors → add to validated* (with confirmation)
ignores **all current errors of the selected schedules** and re-validates at once, so they move to
`validated/` and leave the failed list.
**Input** `a02_imported_Schedules/<State>/<YYYY-YY>/` (RC7 + blocks), `crop_info.csv` (`MAX_WEIGHT`).

**Process**
1. **Selection** (`Selection(season, sample, crops)`, finding F27): only imported schedules with RC7 `SESON` =
   season, `ST` = sample and crop code in the ticked crops (leading zeros ignored) are checked; none found →
   message. `validate(state, year)` without a selection (code / tests only) checks every schedule.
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
4. **Passed** UIDs → copy their RC7 + all block rows into `validated/`. The rows of the **selected** schedules are
   rebuilt on each run (a schedule that now fails is removed); rows of schedules outside the selection stay.
5. **Failed** → one line per error in `validation_failed.csv`, replacing the lines of the selection; lines of
   other seasons / samples / crops stay (the file is deleted when no line is left). *Ignore errors* re-validates
   the same selection.
6. **Ignored errors**: `ignore_errors(state, year, uids)` appends the schedules' current errors to
   `ignored_errors.csv` (`IGNORED_ON, UID` + failed-list columns; no duplicate lines) and validates again.
   During validation an error matching UID + ERROR_FIELD + exact ERROR text in that file does not count;
   a schedule whose errors are all ignored passes (counted in `ignored`). If data changes and a
   *different* error appears, the schedule fails again (only the new error is listed). To undo, delete
   lines from `ignored_errors.csv` and validate again.
6. Result on the sample (Tamil Nadu 2025-26): 1,880 checked, 1,729 passed, 151 failed (291 error lines:
   RC7 values differing from the blocks, missing Block 5.1/9.1/10 rows, condition/affected mismatches, 2 rejected).

**Output**
- `artifacts/a06_1_Validation/<State>/<YYYY-YY>/validated/Sch20RC7.csv`, `Sch20Block*.csv`
- `artifacts/a06_1_Validation/<State>/<YYYY-YY>/ignored_errors.csv` (errors the user chose to ignore)
- `artifacts/a06_1_Validation/<State>/<YYYY-YY>/validation_failed.csv` with columns
  `STAT, YR, SESON, ST, CROPCODE, DIST, VILL, EXPNO, CROPER, ERROR_FIELD, ERROR` (also shown on screen;
  `CROPER` is copied from that schedule's Sch20RC7 row for information — it does not change any check).
- `artifacts/a06_1_Validation/<State>/<YYYY-YY>/done_log.csv` (F47): after a run, a ticked crop **all of whose
  schedules of the season + sample passed** is recorded with the fingerprint of its inputs (every imported table's
  rows of its UIDs, its `crop_info.csv` rows, its ignored errors); a crop that failed is removed. The page then
  **does not list that crop** for that season + sample (note *Already validated, schedules unchanged since (not
  shown): …*) until an input value changes — a new import, an edit in Module 5, crop_info or an ignored error
  (`validated_crops`; owner, 2026-12-04). Re-importing the same values does not count as a change.

#### 6.2 Prepare Estimate — `prepare.py`, `calc.py`, `page_prepare.py`

**UI** the Module 6.1 selection panel (finding F31): **Season** (radio buttons, one) · **Sample** (tick boxes, one or
both) · **Crop(s)** in their own box (4-digit crop codes as tick boxes, 3 columns, scrolls after 3 rows; no *Select
All* / *Clear All*) · **Submit** · *Open estimates folder*. The first season is selected when the page opens (no
sample, no crop). **Ticking a crop code (not cotton) leaves only the codes of the same 2-digit `CROP_CD` in the box —
not ticked, the user ticks the ones wanted; unticking every box shows all codes again** (finding F32). Cotton:
ticking a cotton code ticks all cotton codes and hides the rest (see *Cotton* below); leaving cotton unticks the
samples cotton had ticked. Status / warnings and the result line sit at the bottom next to *Information
Accompanying ⟶*. **Submit is refused until every received schedule of the selection is validated** (Module 6.1;
`data.require_validated`, E21): the page says, in red and in a warning box, how many schedules of which crop code
and sample are still to validate. The pages follow the Access screens in the same order, each tab with a **NEXT** button
(tabs stay disabled until their step is reached; editing the area sheet afterwards disables the report tabs
until NEXT is pressed again):

| Tab | Access object | Content |
|---|---|---|
| Basic Data (BD) | form `estimate` ("ESTIMATE BD") | SEASON, CROP, CROPNAME, SAMPLE, STATE, DISTRICT, DISTRICTNAME, O/S, EXPT, INSPSTATE, REJ, NETWEIGHT, SEED, irr, FERT, MANR, PEST, COND, AFF, the form's AFF / COND check (FALSE: AFF 0 with COND 3/4, or AFF > 0 with COND 1/2), VALIDATED, USED. **A rejected schedule (REJ = 1) is shown in red** (`prepare.rejected`) |
| Area Sheet ✎ | form `area estimate` | "PLEASE CHECK AREA FOR LATEST AREA UPDATION"; **a district with fewer than 4 analysed experiments (EXPT < 4) is shown in red** (`prepare.few_experiments`, legend under the heading); Driage ratio, Recovery ratio, Conversion factor (crop_info — one value for every district: shown only in these boxes, applied to every row, 0 for merge dist code 1), Prepared by; one row per district **with harvested experiments**: CROPCODE, DISTRICT code, DISTRICT NAME, area, EXPT, merge dist code, merge district name (no ratio columns) — area, merge dist code and merge district name are white entry boxes, editable straight away (one click). The area is fetched from `CropWise_District_Area.csv` for CROPCODE + DISTRICT (codes read with their leading zeros restored: 311 → 0311, 5 → 05). Leaving a merge dist code fills the merge district name (still editable). The Excel sheet *Area* has the three ratios once in its header. NEXT = calculate |
| Intermediate Table | report `INTERMEDIATE TABLE` | header (year, crop, STATE, driage ratio, season, sample, prepared by, recovery ratio); DISTRICT, +, DISTRICT (merged), EXPT, Average Yield, CCF, Average Yield (dry), AREA, Avy*Area, TOTAL; WEIGHTED AVERAGE YIELD = Σ Avy*Area / Σ AREA |
| Variance | report `variance` | columns (1) District … (14) Σ(yik)²/ni with the column numbers, TOTAL= row |
| % S.E. | report `%se` | CALCULATION OF (%) S.E.: Sb2, Sw2, Sb2−Sw2, Variance, Variance (dry), SE, % SE — formula, the formula with the values, result |
| Compiled Data | report `BASIC DATA` | header + cf; YIELD, VARIANCE, AREA, PLANNED, ANALYSED, id (state+season+sample+crop+year) |

Labels as in Access: a single selection (one sample, one crop code) is sample CENTRAL / STATE with its
CROPNAME; anything else is COMBINED, sample `12`, crop `<CROP_CD>00`. Cotton (CROP_NM / CROPNAME contains
COTTON) has its own procedure — see *Module 6 for cotton* below. Not yet built: Kerala whole-year crops — refused
with a message (brief: "designed later").

**Input** Master List (planned rows of the selection) + imported Sch20RC7 (receipt status `STAGIN`, `REJ`)
+ **validated** Sch20RC7 (values: `QTYP`→NETWEIGHT, `STYPE, IRR, FERTC, MANUR, PEST, CROPCON, AFFECT`) +
crop_info ratios + district areas (typed; kept in `CropWise_District_Area.csv` per CROPCODE + DISTRICT).

**Process** (Access names in brackets) — `calc.py` reproduces the Access chain exactly
1. Harvested experiments `[central harvest → estimate1]` = validated schedules with `STAGIN = 1` (REJ is not
   looked at, as in Access).
2. Per district `[Query1, Copy Of Query2]`: n = experiments, Σy, Σy², **total village** = the O/S codes
   `01`…`30` of the district that have 1 or 2 experiments; `[Query4, COL11NIJ2]` col11 = Σ_O/S (Σy)²/n,
   nij² = Σ_O/S n² (y = NETWEIGHT g/plot). The O/S is taken within the district over every selected sample and
   crop code (as Access).
3. Area sheet `[area estimate]`: area, ratios and merging per district. **merge dist code** M on district D =
   district M's village, n, Σy, Σy², col11, nij², area and cf are added to D (`[copy of merge, Copy of
   finalestimatequery]`); district M itself carries merge dist code **1** — its row becomes 0, and entering 1
   sets its conversion factor, driage ratio and recovery ratio to 0 (the form's AfterUpdate), so D's
   cf = cf_D + 0. Checks before calculating (Access would silently give a wrong figure): every area and ratio
   is a number; M is another district of the sheet, merged into one district only, and has code 1; every
   code-1 district is merged into some district.
4. `[finalquery]` per district: mi−1, ni−mi, i = round((n²−nij²)/(n(m−1)), 2), ai²/ni = round(A²/n),
   green yield = round(Σy/n), dry yield = round(green · ccf) with ccf = driage · recovery · cf of the row,
   avy·area = dry · A, col12 = round((Σy)²/n), check = 2.
5. `[INTERMEDIATE TABLE]` **Yield** = round(Σ avy·area / ΣA) kg/ha; CCF = average of non-zero ccf.
6. `[variance]` totals col.6 Σ(mi−1), col.7 Σ(ni−mi), col.9 ΣA, col.10 Σai²/ni, col.13 Σcol11, col.14 Σcol12;
   col.11 = Σ round(ai²/ni · nij² / (n·i)) and col.12 = Σy² — both 0 when Σi = Σcheck (every village has 2
   experiments).
7. `[%se]` Sb2 = round((col13 − col14)/col6); Sw2 = round((col12 − col13)/col7) ("Not Applicable" when
   col12 = 0); Variance = round(Sb2·col10/ΣA²) or round((Sw2·col10 + (Sb2−Sw2)·col11)/ΣA²);
   **Variance (dry)** = round(Variance · CCF²); **SE** = round(√Variance(dry), 2); **% SE** = round(SE·100/Yield, 1).
8. `[BASIC DATA]` "Compiled Data": Yield, Variance (dry), Area, Planned (Master List rows), Analysed (Σn), id
   → row in `All_Est_Values.csv` (+ SE, % SE, Rejected, ratios). The id is the Estimate ID of 6.3:
   State_Year_Season_Sample_CropCode(2-digit), sample 1 Central, 2 State, 3 both (`33_2025-26_1_1_03`).
   The sample on every page is the one selected: Central, State or Combined (Access wrote COMBINED also for one
   sample with two crop codes).

Rounding = Access `Round` (half-to-even) = Python `round`; a division by zero or a missing area gives "blank"
like Access Null. Verified on every estimate stored in `ESTIMATE.accdb`: the final table from the stored
district figures and area sheets matches in 151 of 151 (merges and combined estimates included); the district
figures from the experiments match in 86 of 101 single-sample estimates (the other 15 have experiment rows
that were appended twice or edited in the accdb after the estimate).

#### 6.3 Information Accompanying — `info.py`, `page_info.py`

**UI** the Module 6.1 selection panel: **Season** (radio buttons) · **Sample** (tick boxes, one or both) · **Crop** in its
own box (2-digit crops with CROP_NM and their 4-digit codes, radio buttons — one crop, as the form is per crop) ·
**Submit** (a season, a sample and a crop are required; the first season is selected when the page opens; **refused,
with the same message as 6.2, until every received schedule of the crop and sample(s) is validated** — E21). Not for cotton
(cotton runs as a whole from 6.2; the page's description saying so is no longer shown, F47). Then the form
**exactly as its print `test-data/04_estimate/IA.pdf`** on one scrolling page — the same boxes, captions, colours
and places (`info.layout()` → `core.cells.Form`, 52 equal columns × 32 rows, drawn by `FormSheet`): title;
left YIELD ESTIMATE … FOR YEAR, STATE / CROP, SEASON / SAMPLE, PREPARED BY, DETAILS ON YIELD RATE KG/H with the
5-year table; right DETAILS OF RECEIPT OF SCHEDULES and DISTRIBUTION OF GREEN 'YIELD RATE'; ANCILLARY
INFORMATION; CROP CONDITION | REASONS FOR CROP DAMAGE/BELOW NORMAL; DUE DATE, DATE OF SUBMISSION,
`ID[State_Year_Season_Sample_CropCode(2-digit)]` and its value; footer NSO (FOD), AGRICULTURAL STATISTICS WING
(owner: "HQRS" → "WING", "FARIDABAD" removed). Nothing else that is not on the PDF. Font 10 pt (screen and sheet).
The page opens with the default selection (it does not take the selection of 6.2).

The green boxes are entry boxes, editable straight away and pre-filled:
- YEAR, STATE, CROP, SEASON, SAMPLE (CENTRAL / STATE / POOLED) from the selection; PREPARED BY from this year's
  saved row, else the 6.2 estimates of the crop;
- previous-year counts (receipt, yield classes, ancillary, crop condition, reasons) from the previous year's
  `All_Crops.csv` row (`IA_<count>`);
- the 5-year table: Year = the 5 previous years, latest first (2024-25 … 2020-21 for 2025-26); ICS Yield (with
  SE%) = `YIELD(PCT_SE)` of the same estimate in that year's `All_Crops.csv`, e.g. `1000(5.20)`; CES Yield (with
  SE%) = `CES_yield(CES_%SE)` of the crop in that year, e.g. `987(2.93)`. Typing another year fetches its values;
  `NA` (also `na`, `N.A.`) = data not available for that year — saved as `NA` (`CES_yield` / `CES_%SE`, or
  `YIELD` / `PCT_SE`) and skipped by 6.4 / 6.5;
- DUE DATE, DATE OF SUBMISSION from this year's row.

Previous PLANNED, the percentages, cum. %, total and the ID follow as you type. *Save Information Accompanying*,
then *T-test ⟶*. *T-test ⟶* is enabled straight away when this year's Information Accompanying of the crop and
sample is already in `All_Crops.csv`; any change on screen disables it until Save (undoing the change enables it
again).

**Process** (the form's formulas; estimate = planned rows of the crop's codes and the samples, estimate1 =
harvested rows used):
- PLANNED = rows; ANALYSED = harvested − rejected (`Text52`); %OF ANALYSED = round(ANALYSED·100/PLANNED);
  MISSED `STAGIN 2`; LOST `STAGIN 3`; REJECTED `REJ 1`; NOT RECEIVED = no schedule (`IsNull(INSPSTATE)`).
- Yield classes from estimate1 NETWEIGHT: count(< 1001), count(< 5001) − the classes before, …, count(> 25000);
  %age = round(class·100/ANALYSED, 2); cum. % = running sum of the %ages.
- Ancillary (`= 1`): ACTUAL NO. from estimate1, TOTAL = harvested rows (`Text204`), PERCENTAGE =
  round(n·100/TOTAL). Crop condition (`CROPCON 1-4`): PERCENTAGE = round(n·100/ANALYSED). Reasons (`AFFECT 1, 2,
  3, 4, 9`).
- Previous year: PLANNED = MISSED + LOST + REJECTED + NR + ANALYSED; percentages over the previous ANALYSED.
- ID = state code _ year _ season code _ sample code (1, 2, 3 = pooled) _ 2-digit crop code (§8 E10).

**Save** (`info.save`) → `All_Crops.csv` rows (sample: Central, State or Pooled):
- this year: `ID`, `IA_<count>` of the current year, `PREPARED_BY, DUE_DATE, SUBMISSION_DATE`;
- previous year: the previous-year counts when typed or changed (`SOURCE = entered in 6.3`);
- each year of the 5-year table: a changed CES `1521(3.91)` → `CES_yield = 1521`, `CES_%SE = 3.91` on every row
  of the crop in that year's `All_Crops.csv`; a changed ICS `yield(%SE)` → `YIELD, PCT_SE, VARIANCE, SE` of the
  estimate's row of that year.

The sheet *IA* — the complete form, merged cells, A4 landscape, **Fit Sheet on One Page** — is written into
`<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx` (`03_KHARIF_JOWAR.xlsx`), second after *Confidential* (an older
*Information Accompanying* sheet is removed).

#### 6.4 T-test — `ttest.py`, `ttest_sheets.py`, `page_ttest.py`

**UI** the Module 6.1 selection panel without Sample: **Season** (radio buttons) · **Crop** (2-digit, radio buttons —
one) · **Submit**; the first season selected when the page opens; not for cotton. Tabs *T-test Central · T-test State · T-test Pooled*, each drawn
exactly as its sheet of the T-test workbooks in `test-data/04_estimate/T-test and Confidential` (a `Form`, columns
A–M with the sheets' widths, drawn by `FormSheet`, written to Excel with merged cells); *Confidential Sheet ⟶*.

| Tab / sheet | single-fold | double-fold |
|---|---|---|
| T-test Central | `comb('c)` of `single-fold T-test/1 Central.xlsx` | `comb('c)` of `double-fold T-test/01 Central.xlsx` |
| T-test State | `comb('S)` of `single-fold T-test/2 State.xlsx` | `comb('S)` of `double-fold T-test/02 State.xlsx` |
| T-test Pooled | `pool(p)` of `single-fold T-test/2 State.xlsx` | `pool(p)` of `double-fold T-test/02 State.xlsx` |

comb sheets: INTERMEDIATE TABLE "4"; State / Year / Crop, Season / Prepared by (pink boxes); Combined Sample
(<sample>); the varieties (CROPNAME) with Yield Rate (Yᵢ), Variance (Vᵢ), Area (Aᵢ); *data for confidential
sheet* CES YIELD, CES %SE, CES REF YEAR, PLANNED / ANALYSED <sample>; *FOR T TEST* Pre Yield / Pre Variance
(State also pre yield / variance pooled); Combined Yield and Variance as fractions, SE = √Variance, % SE; T - test
Current vs Previous and Current vs CES (`= √ (Y₁ - Y₂)/(V₁ + V₂) = ± t < 1.96 Insignificant`). Single-fold:
Yield / Variance <sample> and the rows the single-fold sheets hide (title, varieties, area, combined yield /
variance, S.E.) hidden too. pool sheet: Central / State Y and V, Pooled Yield and Variance, SE, % SE, T - test
Current Pooled vs Previous Pooled, Pooled vs CES, Central vs State. Labels in English (the workbooks: राज्य, वर्ष,
फसल, मौसम).
**Input** `All_Est_Values.csv` (rows of the season and CROP_CD) + CES (`store.latest_ces`: this year's
`All_Crops.csv`, else the latest of the 5 years before — the reference year; `NA` skipped) + the previous year's
`All_Crops.csv` rows (Central / State / Pooled; a variance missing there = (Y · %SE/100)², for a yield typed in
6.3 as `yield(%SE)`) + Prepared by of the 6.2 rows.
**Process** (the sheets' formulas; ROUND = Excel, half away from zero), per sample:
- **double-fold** when the crop has two 4-digit codes in the Master List and a single-code 6.2 estimate
  exists for each: Y = ROUND((Y1·A1 + Y2·A2)/(A1+A2), 0), V = ROUND((A1²·V1 + A2²·V2)/(A1+A2)², 0) (n varieties
  → n-fold, same formula, varieties two per row);
- **single-fold** when the crop has one code (or one 6.2 estimate covers all codes): Y, V as estimated;
- **pooled** (Central c and State s both present): Y = ROUND((Yc·Vs + Ys·Vc)/(Vc+Vs), 0), V = ROUND(Vc·Vs/(Vc+Vs), 0);
- S.E. = ROUND(√V, 2), % S.E. = ROUND(S.E.·100/Y, 2);
- t = ABS(ROUND((Y₁−Y₂)/√(V₁+V₂), 2)), *Significant* when t > 1.96 — current vs previous year, current vs CES
  (V_CES = (CES yield · CES %SE/100)², shown rounded) and, for Pooled, Central vs State. Missing inputs → "N.A.".
**Output** each tab as its own sheet (one page, A4 landscape) in `<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx`,
after *IA* in the order *T-test Pooled, T-test Central, T-test State*; the estimate
columns of the rows Central, State, Pooled in `All_Crops.csv` (`ID, YIELD, PCT_SE, VARIANCE, SE, AREA, PLANNED,
ANALYSED, FOLD, T_PREV, SIG_PREV, T_CES, SIG_CES (, T_CS, SIG_CS)`; the 6.3 columns of those rows are kept).

#### 6.5 Confidential Sheet — `confidential.py`, `page_confidential.py`

**UI** the Module 6.1 selection panel without Sample: **Season** (radio buttons) · **Crop** (2-digit, radio buttons —
one), the first season selected when the page opens (not for cotton) ·
**Generate Confidential Sheet** (enabled only when 6.4 has saved estimates — yields typed in 6.3 / 7.4 do not count, F51 —
(YIELD) in `All_Crops.csv` for the crop) · *Open estimates folder*, then the sheet **exactly as conf('P) of
`double-fold T-test/02 State.xlsx`** (`confidential.layout` → `Form` at the sheet's own cell addresses: column A
the margin, rows 1–2 empty, the form in B3:W29; the sheet's column widths and row heights (default 24 pt), font
**Mangal 11** (agency names 16), top-aligned, no wrapping, medium rules (thin under D8), number formats; drawn
by `FormSheet`; Hindi captions as the sheet, values in English): राष्ट्रीय सांख्यिकी
कार्यालय (क्षे.सं.प्र.) · गोपनीय · कृषि सांख्यिकी मुख्यालय, फरीदाबाद · scheme line · राज्य / वर्ष / मौसम / फसल · the
heading block (एजेंसी, चालू वर्ष / पिछला वर्ष / GCES year, प्रतिशत अंतर (2) − (3) / (3) x 100 and (2) − (4) / (4) x 100,
नियोजित, विश्लेषित, प्रत्युत्तर) · column numbers (1)–(9) · rows केन्द्रीय, राज्य, एकीकृत · notes · remark lines (2) and
(3) with an **editable box** after each · टी-14011 / <state> / प्राक्क. / <crop> / <year> / कृ.सां. · दिनांक ·
V27 **निदेशक / उप निदेशक** (owner; the original has निदेशक) · प्रतिलिपि सूचनार्थ. *Save Confidential Sheet* writes the
typed remarks; after that **Save Estimate PDF** is enabled (a remark changed afterwards disables it until saved
again). It saves every sheet of `<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx`, first to last, into
**`<Crop_cd>_<Season Name>_<Crop_Nm>.pdf`** in the same folder — each sheet with its own print set-up (Excel's
"Save as PDF", `core/office.excel_to_pdf`: Excel driven through PowerShell COM, no extra Python package; needs
Microsoft Excel; written to a temp file and moved into place).
**Process** (the sheet's formulas), per agency: (2) D = 6.4 yield, F = its % S.E.; (3) H = previous-year
yield, J = ROUND(√V_prev·100/Y_prev, 1) for केन्द्रीय and ROUND(…, 2) for राज्य and एकीकृत (as J14 / J16 / J18);
(4) L, N = CES yield and % S.E. (this year or the latest of the 5 years before; L10 its year);
(5) Q = (D − H)·100/H, R = * when 6.4 Current vs Previous is significant; (6) S = (D − L)·100/L, T = * for
Current vs CES; (7) U, (8) V planned / analysed (एकीकृत: U14 + U16, V14 + V16); (9) W = V·100/U. Displayed with
the sheet's formats (0.00 for % S.E. and differences, 0.0 for response).
**Input** `All_Crops.csv` of this and the previous year (a previous variance missing = (Y·%SE/100)²); CES as 6.4.
**Output** sheet *Confidential* — **first sheet** of `<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx` with the print
set-up of conf('P): A4 landscape, scale 90 %, margins 0 (header / footer 0.51"), centred horizontally and
vertically, print area B3:W29, Page Break Preview at 85 % (an older *Confidential Sheet* is removed); the remarks in `All_Crops.csv` (`CONF_REASONS`, `CONF_REMARKS` on every estimate row of the crop) and
shown again next time.

#### Module 6 for cotton — `cotton.py`, `cotton_book.py`, `page_cotton.py` (from 6.2)

Port of `test-data/04_estimate/Cotton-4-picking/KH_4_Picking_Cotton_Estimate.xlsx` (sheets `cal`, `Cotton`,
`info(p)`, `T-test`, `conf(p)`; its 24,000 formulas re-implemented, Excel ROUND). Verified on the workbook's own
data: every statistic of sheet Cotton (Σx' 148475, x̄ 5711, ȳ 6352, R 1.112, X̄ 5251, SXx, SYy, SXY, S²x, S²y,
S²xy, r 0.91, t 10.81, yR 5839.11, V(yR) 92956, y(RT) 5692.21, V(yRT) 92199 …) and the receipt, yield-class,
crop-condition and reasons counts of info(p).

**6.2 selection** (`selection.cotton_ticks`): ticking any cotton crop code ticks all cotton codes of the season
(COTTON_A and COTTON_B, e.g. 1211, 1212, 5511, 5512) and hides the other crops; unticking a cotton code unticks
all cotton and shows every crop again; ticking another crop hides the cotton codes. Cotton takes both samples
("Combined": the sample boxes are ticked and locked). A **Cotton** bar appears: radio buttons *2-picking* /
*4-picking* and the **Ginning Ratio** box; **Submit** is enabled only when both are given. Submit runs the whole
of Module 6 for cotton; there is no district area. 6.3 – 6.5 do not list cotton.

**Plots** (Master List of both samples, imported Sch20RC7 status, validated Sch20RC7 flags, validated
**Sch20Block5p2** picking weights, kg → g):
- A-type (COTTON_A codes): **x** = weight of the first 2 or 4 pickings (SRL 1..2 / 1..4 — "Gross 2 / 4
  (picking)"), **y** = all pickings (the `Total` row SRL 99, else the sum); B-type (COTTON_B): one weight, all
  pickings.
- not weighed: `m` missed (STAGIN 2), `l` lost (3), `r` rejected (REJ 1), `nr` not received (no schedule;
  harvested but not validated or without a picking weight — warned).

**Calculations** (sheet Cotton; na, nb = weighed A, B plots; N = na + nb):
x̄ = R(Σx/na), ȳ = R(Σy/na), R = R(ȳ/x̄, 3), R² = R(R², 2), X̄ = R((Σx + Σxb)/N); SXx = Σx² − R((Σx)²/na),
SYy, SXY likewise; S²x = R(SXx/(na−1)), S²y, S²xy; r = R(SXY/√(SXx·SYy), 2), r², t = R(r·R(√(na−2),5)/R(√(1−r²),5), 2);
composite conversion factor **CCF = R(Gr·Cf, 5)** (ginning ratio × conversion factor);
**ratio**: yR = R(R·X̄, 2), lint R(yR·CCF), V(yR) = R((S²y − 2R·S²xy + R²·S²x)/na) + R((2R·S²xy − R²·S²x)/N),
[V] = R(CCF²·V, 2), SE = R(√[V], 2), %SE = R(SE·100/lint, 2);
**regression**: y(RT) = ȳ + R(S²xy(X̄ − x̄)/S²x, 2), lint R(y(RT)·CCF), b = R(S²xy/S²x, 2), b², S²yx =
R((SYy − b²·SXx)/(na−2)), V(yRT) = R(S²yx/na + (S²y − S²yx)/N) + R(S²yx(X̄ − x̄)²/SXx), [V] = R(CCF²·V), SE, %SE =
SE·100/lint. **The method with the lower % S.E. is the estimate** (sheet T-test: yield, variance, % S.E.).

**Tabs** (each drawn from its saved sheet by `core.sheet_form` — fonts, sizes, fills, borders, number formats,
widths, heights as the reference workbook): *BD-Cotton_A · BD-Cotton_B · Prev_year_details ✎ · Calculations ·
Information Accompanying ✎ · T-test · Confidential ✎*, each with NEXT.
- **Prev_year_details** (the sheet's skin-coloured input cells + conversion factor / driage ratio): fetched —
  conversion factor and driage ratio from `crop_info.csv`, ginning ratio from 6.2, CES yield / % S.E. /
  reference year (`store.latest_ces`), previous yield and variance and the previous Information Accompanying
  counts from the previous year's `All_Crops.csv` row (crop code of COTTON_A, SAMPLE *Combined*), the 5-year
  table (ICS yield, % S.E.; CES yield, % S.E.) from the rows of those years. Editable; blank = enter by hand.
  **NEXT** saves the changed values into the `All_Crops.csv` of those years (previous year: YIELD, VARIANCE, SE,
  PCT_SE, IA_<count>; each 5-year line: YIELD / PCT_SE, CES_yield / CES_%SE; the CES reference year: CES) and
  the ratios into `crop_info.csv`, then recalculates every sheet.
- **Information Accompanying**: as `info(p)`: receipt (Planned = Analysed + Missed + Lost + Rejected + NR),
  yield classes of x (FIXED %), ancillary (Irr, HY, Fertiliser, Manure, Pesticides; % of Analysed), crop
  condition, reasons, current and previous; Due Date / Date of Submission typed (saved with NEXT).
- **T-test**: Current vs Previous and Current vs CES (V_CES = (CES·%SE/100)²), t = |R((Y₁−Y₂)/√(V₁+V₂), 2)|,
  1.96. **Confidential**: conf(p), one row सम्मिलित: (2) yield (% S.E.), (3) previous (R(√V·100/Y, 1)),
  (4) GCES, (5), (6) = R(·, 1) with *, (7) planned, (8) analysed, (9) response; remark lines (2) and (3) typed.

**Output** (`artifacts/a06_2_Estimates/<State>/<Year>/<Season>/`):
- `<Crop_cd>_<Season Name>_<Crop_Nm>.xlsx` (`12_KHARIF_COTTON.xlsx`; crop code of COTTON_A, crop name COTTON):
  sheets *Confidential, T-test, Information Accompanying, Calculations, Prev_year_details, BD-Cotton_B,
  BD-Cotton_A* (the tabs in reverse order), written into `resources/cotton_estimate_template.xlsx` — the reference
  workbook's layout, fonts, sizes, formats, print set-up (`tools/make_cotton_template.py` makes the template:
  sheet `cal` and formulas removed, BD sheets cut to their two style rows; the fraction text boxes of conf(p)
  become cells).
- `All_Est_Values.csv`: a row with **SAMPLES 4** (Combined), CROPCODES all cotton codes, YIELD, VARIANCE, SE,
  PCT_SE, PLANNED, ANALYSED, REJECTED, ratios, + METHOD, PICKING, GINNING_RATIO, COMPOSITE_FACTOR.
- `All_Crops.csv`: the row **SAMPLE_CODE 4, SAMPLE Combined** (ID `33_2025-26_1_4_12`) with the estimate, T-test,
  IA_<count>, dates, prepared by, remarks, METHOD, PICKING, GINNING_RATIO.

### Module 7 — Status Report  `m07_status_report/`

Four sub-modules, each with the Module 6.1 Season card (**first season selected when the page opens**), one tile and
*Open folder* (the season's folder `artifacts/a07_Status_Report/<State>/<YYYY-YY>/<Season Name>/`). Clicking
*7 Status Report* opens 7.1. 7.1 → 7.2 / 7.3 → 7.4 build on each other's files. **A result saved before for the
season is found on arrival / season change and not built again** (7.1 shows it; 7.2 – 7.4 offer it) — the tile
builds it again (F39). **No "Developed by" line in any Module 7 workbook** (F38).

#### 7.1 RC7 Preparation  `rc7.py`, `rc7_cleaning.py`, `page_rc7.py`

**Purpose** Prepare the RC7 of a season: the imported Sch20RC7 with NEXP, NEXNR and CONFAC filled in, then cleaned
with the owner's RC7 cleaning script (`test-data/11_RC7_Cleaning_Script/01_RC_Cleaning_Script.py`).

**UI** the Module 6.1 selection panel, Season card only (radio buttons, `SEASONCODE · SEASONNAME`; **the first season
is selected when the page opens**) + tile **Generate RC7** + *Open folder*. Below: a status line (files saved +
warnings) and tabs **Crop summary** (per sample and crop: NEXP, RECEIVED, NEXNR, CONFAC and the estimate it came
from) and **Central RC7 (n)** / **State RC7 (n)** (the saved tables, **without EXPTID and SRL**; they scroll inside
the tab). **On arrival and when a season is chosen, the season's saved `RC7.csv` is shown** (`rc7.load_saved`: one tab
per `ST`, the crop summary rebuilt from its NEXP / NEXNR / CONFAC columns, estimate column "(saved RC7.csv)") with the
date it was saved; *Generate RC7* builds it again (F39).

**Input** `a01_MasterList_db/<State>/ML_<Year>.csv`, `a02_imported_Schedules/<State>/<Year>/Sch20RC7.csv` (the
imported one, as the brief says, not the Module 6.1 validated copy) and
`a06_2_Estimates/<State>/<Year>/<Season Name>/All_Est_Values.csv`.

**Process** (`service.generate`), on the Sch20RC7 rows of the selected season (`SESON`), for each sample `ST` and
crop `CROP`:
1. `NEXP` (every row) = Master List rows of the season, sample (`SAMPLE` = ST) and crop (`CROP_CD` = CROP);
2. `rcvd` = Sch20RC7 rows of the season, sample and crop;
3. `NEXNR` (every row) = NEXP − rcvd;
4. `CONFAC` (each row) = 10000 × Driage Ratio × Conversion Factor × Recovery Ratio of the row's estimate in
   All_Est_Values.csv — **Ginning Ratio in place of the Driage Ratio for cotton** (CROP_NM with COTTON or a
   GINNING_RATIO). A blank Conversion Factor / Recovery Ratio counts as 1 (cotton rows leave them blank); a blank
   driage / ginning ratio, or no estimate, leaves CONFAC blank (warning). The row's estimate
   (`service.find_estimate`): same season; SAMPLES lists ST or is 4 (Combined, cotton); CROPCODES lists the row's
   4-digit CROPCODE, else the same 2-digit crop; preferred: crop code listed, sample listed, fewest samples, latest
   UPDATED_ON. Rounded to 4 decimals (e.g. 10000 × 0.93 = 9300).
5. `cleaning.clean_rc7(rows, state_cd, season_cd, st_cd, year)` — the script's rules, ported unchanged (verified
   identical on the 1,887 Tamil Nadu rows, all four season × sample runs): drop duplicates, all numeric, keep STAT
   = state, SESON = season, ST = sample; `YR` = **2025 for 2025-26 (the start year, as in the NSO RC-7 data of
   the reference State Details file — F34)**; CROP 55 → 12, 57 → 56,
   52 → 14; the REJ, RSV, REXML, CFC, RCSSN, EQS*, QTYG / QTYP, E13, E14, AFFECT, NIRR / IRR, COD* / QT*, FERTC
   rules; every "lost" column blank when STAGIN = 3.

The crop counted in steps 1 – 3 is the **cleaned** CROP: the script's merge (55 → 12, 57 → 56, 52 → 14) is applied
to RC7 CROP and Master List CROP_CD first, so a merged crop (cotton A + B) gets one NEXP for all its rows (F34).

**Output** `artifacts/a07_Status_Report/<State>/<YYYY-YY>/<Season Name>/RC7.csv` (owner, 2026-12-01; first
`a08_RC7/<State>/<Year>/<Season>_RC7.csv`) — **one file per season with the Central rows, then the State rows** (owner; each sample is cleaned separately, as the
script cleans one ST at a time, and the results are stacked; the screen still shows one tab per sample). Columns = the
Sch20RC7 layout (`RC … AFFECT` with NEXP, NEXNR, CONFAC filled), **without `EXPTID` and `SRL`** (owner, 2026-12-01;
not on the screen either since the same day) and without the app's `CROPCODE, UID, TIMESTAMP`;
values written as text, whole numbers without `.0`, blanks for the script's NaN / None.

**Errors** no Master List; season not in the Master List; no Sch20RC7 imported, or none for the season.

#### How 7.2 and 7.3 work — the NSO report workbooks, evaluated  (F35)

The owner's report workbooks (`test-data/05_annexures/TAMILNADU(RB)-(D)Bilingual/`) are a chain of linked Excel
files: *CY / PY State Details & Capital-N* (sheets **RC-7** = the RC7 rows — exactly the 59 columns of RC7.csv — and
**Crops** = state, year, season and crop list with Hindi names) → *RC-7 Tables CYS-1 / CYS-2 / PYS-1 / PYS-2*
(current / previous year × season 1 / 2: Basicdata, yield, villages, Stdev, %se and Table-Y1(o) … Y13(o)) →
*7RC-7 TY-series* (Basicdata, cal, Table Y-8(I) / Y-9(I) / Y-10(I)) → *RC-7 TAnnex* (Crops CY / PY, Annex-19 … 24)
→ the printed books *1Tables S-1* (RC7-Y1 … Y13), *1Tables 8,9,10-Y* (Tab 8 / 9 / 10) and *1Annexures(Bi)* (year,
Annex-XIX … XXV). The cells are COUNTIFS / SUMIFS / AVERAGEIFS / IF / ROUND / STDEV / FIXED … formulas.

The app keeps **those formulas** and evaluates them:
- `tools/make_status_report_model.py` copies every formula of the chain (read only) into
  `resources/status_report_model.json.gz`, with each workbook's link table (`[n]` → book), and copies the layout of
  the output sheets into `resources/status_tables_template.xlsx` / `status_annexures_template.xlsx` (formula cells
  emptied; protection and links removed; the reference's *"Developed by: …"* lines left out — F38). Two fixes: TAnnex `Crops CY!B5` (a typed 4) is linked to the season again;
  Annex-XX's two labels borrowed from the RC-1 / RC-3 annexure books ("(%)", the season name) are written in.
- `core/xlcalc.py` is a small Excel evaluator (operators, ranges, links, the functions above, Excel's blank / text /
  error rules, lazy IF).
- The big row-by-row helper sheets (Basicdata, yield, villages, Stdev, %se, cal) are computed with numpy
  (`status_sheets.py`), column by column from each column's reference formula (sample, season cell, IRR).
- `inputs.py` builds the State Details books: **RC-7** = 7.1's RC7.csv of the year, **RC-7(PY)** = RC7.csv of the
  previous year (same season; missing → no rows + warning); **Crops** from the Master List: STATENAME (upper case),
  state code, HSTATENAME, YEAR label, SEASONNAME / code / HSEASONNAME, the season's crops in Master List order as
  RC7 has them after 7.1's merge (cotton A + B = one crop; name = the common part of CROP_NM, e.g. COTTON; Hindi =
  HCROPNAME without असिंचित / सिंचित / ए / बी), at most 15 (the tables' rows); the previous year uses the same crop
  list (the annexures put both years side by side by row).
- Verified (`tests/test_m07_report.py`): fed with the reference State Details data, the model reproduces Excel's
  cached values of every RC-7 table (CY and PY), TY table and TAnnex annexure — over 8,000 cells checked in the test,
  all ~45,000 in the development check; the printed books differ only where their cached values are stale.
- Rows: an output row with formulas is shown when one of them has a value (a number or text with a letter / digit)
  and hidden otherwise (empty crop / district slots, which the reference author hid by hand); the rows of a
  vertically merged box follow its first row. Hidden columns stay as in the reference.
- **Same fields as the reference** (checked cell by cell on TN Kharif 2025-26, 2026-12-01): every text cell, merged
  range, column width / hidden column, print area, page set-up and header / footer of each output sheet equals its
  reference sheet; the only differences are the data and the rows shown or hidden by it (more crops in TN Kharif
  than in the reference Rabi book) and the removed *Developed by* lines.

#### 7.2 Tables  `report.generate_tables`, page `TablesPage`

**UI** Season card + **Generate Tables** + *Open file* (the workbook in Excel) + *Open folder*; a status line (file
saved, number of sheets, warnings). **No workbook data on the screen** (owner, 2026-12-01). On arrival / season
change an existing `Tables.xlsx` of the season is offered: "saved on <date> — Open file to see it, or Generate
Tables to build it again" (F39). **Output** `Tables.xlsx`: RC7-Y1 … RC7-Y7, Tab 8, Tab 9, Tab 10, RC7-Y11,
RC7-Y12, RC7-Y13, Table Y-8(I), Table Y-9(I), Table Y-10(I) — layout, fonts, merges, widths and print set-up of the
reference sheets. Check: Kharif 2025-26 TN, RC7-Y1 all crops 640 planned, 587 checked at harvest (91.72 %) — the
same as Module 3's Control Register.

#### 7.3 Annexures  `report.generate_annexures`, `annex_manual.py`, `yields.py`, page `AnnexuresPage`

**UI** as 7.2 with **Generate Annexures** (no workbook on the screen) and, under it, **four tabs** of the annexures
prepared by hand from outside data (owner, 2026-12-04, F52 / F54): **Annex-XVI · Training**, **Annex-XVII · Crop-wise
response**, **Annex-XVIII · Supervision** (this year and the previous year; see *Annex-XVI / XVII / XVIII on the
screen* below) and **Annex-XXV · 5-year yields** (every crop of the season with its lines ICS Central, ICS State, ICS
Pooled, CES for the five years; see *5-year yields on the screen* below). The tabs are filled from the saved CSV
files; the user fills in or corrects them; **Generate Annexures** checks everything typed (unreadable values are
listed, nothing is saved), saves the changes, then prepares the annexures. The notebook takes the height of the
selected tab. **Output** `Annexures.xlsx`: Annex-XVI, XVII, XVIII (F54, below), Annex-XIX … Annex-XXIV (bilingual, from the
TAnnex chain: this year and the previous year side by side) + **Annex-XXV** — the layout of the reference
*Annex-XXV(S1)* (ICS vs CES, typed by hand in Excel) filled from each year's `All_Crops.csv` of the **five years**
ending with the selected one: per crop the rows CENTRAL / STATE / POOLED with ICS yield and %SE (POOLED = the
Pooled estimate, or the Combined one for cotton), and in the crop's merged boxes CES yield, CES %SE and ∆% =
(ICS Pooled − CES) × 100 / CES, 2 decimals ("POOLED ONLY"). Years: block 1 = year (left) and year − 1 (right),
block 2 = year − 2 / − 3, block 3 = year − 4. See F36 for the name.

**Annex-XVI / XVII / XVIII on the screen** (owner, 2026-12-04, F54; `annex_manual.py`): prepared by hand from
outside data (training records, DES's CES tables), in the bilingual reference layout (`1Annexures(Bi).xlsx`; the
template sheets are copied by `tools/make_status_report_model.py` as layout only — `MANUAL_OUT`, no formulas). Per
tab one row per year (selected, previous) — Annex-XVII one row per crop with both years side by side:
- **XVI** training of primary workers: Agency (text; default *सांख्यिकी STATISTICAL*), CES training centres organised
  by SASA, covered by NSO as training officer (D:E merged) / as observer, total called, total trained, primary
  workers trained by NSO;
- **XVII** crop-wise response under CES: experiments planned and analysed (%age = analysed × 100 / planned, written in
  the workbook) and the estimated yield (% S.E.). Rows: the season's crops in the Master List — their yield is the
  **CES line of the Annex-XXV tab** (the same box on both tabs; saved in All_Crops.csv) — then **as many added rows as
  the CES data received has crops** (owner, F55): **+ Add crop row** gives a row with a crop-name box, planned,
  analysed and CES yield for both years (saved in Annex_XVII.csv, `CROP_CD` empty, `CES_YIELD`); **✕** removes it
  (dropped from the files at the next Generate Annexures); an added row with values but no name, or a crop name given
  twice, is refused. In the workbook the Master List crops come first, then the added ones; past the sheet's 10 rows
  rows are inserted (`annex_manual.insert_rows`: formatted as the last crop row; merged cells, row heights and the
  print area below move down); unused rows and the sheet's second season block are hidden — one season per workbook;
- **XVIII** supervision of experiments under CES: planned, supervised in total and at harvest, written as
  `8930 (94.27)` (with the % of planned); the second season block hidden.

Values: a number, `NA`, or empty. Saved per year in `a07_Status_Report/<State>/<Year>/<Season>/Annex_XVI.csv`,
`Annex_XVII.csv`, `Annex_XVIII.csv` of **that** year (`STATE, YEAR, SEASON_CODE, SEASON[, CROP_CD, CROP_NM]`, the
fields; one row per season — per crop for XVII, whose season rows are rewritten in both years when any of them
changed; XVI / XVIII rewrite only a changed year), so next year the
previous-year rows are filled in from this year's files. Headings written by the app: state line, titles with the two
years, year labels, season line (`मौसम: … / SEASON: …`), crop names (Hindi / English).

#### 7.4 Charts  `charts.py`, page `ChartsPage`

**Input** (F51) the yields of Annex-XXV read straight from **each year's `All_Crops.csv`** (`report.yield_rows`:
ICS Pooled — Combined for cotton — and CES of the selected year and the 4 before; `charts.trends_of`) — 7.3 need
not run first. **Output** `Charts.xlsx`, sheet `Chart-V`: per
crop with an ICS or CES yield in the five years a block (one printed page): *CHART – V(a)* / *TREND OF YIELD RATES
UNDER ICS & CES <first> to <last>* / *CROP: <name>*, a line chart as `test-data/12_Charts/08 Charts - Color.docx` —
ICS (Pooled) blue circles, CES orange triangles, values on the points (ICS above, CES below), legend at the bottom,
y axis *Yield Rate (Kg./Hect.)*, years oldest first — the data table beside it, and *Note: CES Data Not Received for
…* under it. **UI** as 7.2 with **Generate Charts**; the status names the crops charted; no chart on the screen
(owner, 2026-12-01). **No data entry on this page** (owner, 2026-12-04, F53 — the same as Annexures): missing
yields are filled in on 7.3 Annexures, whose grid saves them in the All_Crops.csv files the charts read; a crop
without any yield is named in the status with that hint.

**5-year yields on the screen** (7.3 only; owner, 2026-12-04, F51 – F54; `yields.py`, tab *Annex-XXV* of
`page_reports.AnnexuresPage`): a grid — per 2-digit crop of the season in the Master
List (`inputs.context`, as Annex-XXV) one row per line — **ICS Central, ICS State, ICS Pooled, CES** — and per year
(oldest first) one box, filled from the files.
Typed as `1000`, `1000(5.20)` (yield with % S.E.) or `NA` (as 6.3). An ICS yield computed in Module 6 (6.4, or the
6.2 cotton run — a row whose `SOURCE` is not *entered in …*) is shown shaded and cannot be typed over; CES is always
typeable. **Generate Annexures** first checks the typed values (any that cannot be read are listed and nothing is
saved), saves the changed ones, then makes the annexures:
- an ICS line → `YIELD, PCT_SE, VARIANCE, SE` of its estimate row (Central / State / Pooled — Combined for cotton),
  `SOURCE = entered in 7.3`;
- CES → `CES_yield, CES_%SE` of every estimate row of the crop that year (rows written in the same save included);

in `a06_2_Estimates/<State>/<Year>/<Season Name>/All_Crops.csv` of **that** year (created when missing; ID
`State_Year_Season_Sample_CropCode`). So the values are used next time by 6.3 (5-year table), 6.4 (previous-year
yield, CES), 6.5, 7.3 (Annex-XXV) and 7.4 (charts). When the season's Charts.xlsx was made before the saved
values, the status asks to generate it again. The grid is reloaded from the files after each run.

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
design; **items marked ❓ need the owner's confirmation**. Rows keep the module numbers of their time: before F49
Validate Schedules was Module 6, Crop Estimates Module 7 (7.1 – 7.4) and Status Report Module 8 (8.1 – 8.4); now
6.1, Module 6 (6.2 – 6.5) and Module 7 (7.1 – 7.4).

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
| F12 | Module 8 text copied from Module 6, Module 9 undefined (Module 7 specified 2026-11-29). | **Module 8 specified 2026-12-01 (F34 – F36)**; **Module 9 removed from the app (owner, 2026-12-01: "remove module 9 completely for now")** — registry line and `placeholder_page.py` deleted. |
| E1 | Access counts a village only when its O/S (`01`–`30`) has 1 or 2 experiments and takes the O/S within the district, so in a combined selection O/S 01 of different samples / crop codes is one village. | **Exactly as Access** (owner: "calculations exactly same", 2026-11-29); the earlier key (sample + crop code + O/S) is dropped. In a combined C+S selection, villages with 3–4 experiments are therefore not counted, as in Access. |
| E2 | The estimate chain's `central harvest` keeps rejected schedules (only the unused `central + state harvest` drops them). | **As Access**: harvested = validated and `STAGIN 1`; REJ is only counted (Rejected). |
| E3 | Brief: 7.1/7.2 input is the validated Sch20RC7, but missed / lost / rejected schedules never pass validation. | Receipt status (planned, missed, lost, rejected, NR) from the imported Sch20RC7; experiment values only from the validated one; harvested-but-not-validated schedules are reported and left out. |
| E4 | Access adds the cf of a merged district to its target (`cf = cf₁ + cf₂`); the form zeroes the ratios of a district given merge dist code 1. | **As Access**: per-district ratios on the area sheet (pre-filled from crop_info), code 1 zeroes them, cf summed. A merge whose source does not carry code 1 (double counting in Access) is refused. |
| E5 | The Access area sheet lists only districts with harvested experiments. | **As Access**; districts of the selection without an analysed experiment are named in a warning. |
| E6 | Brief names both `All_Crops.csv` and `All_Est_Values.csv` for the 7.1 results. | `All_Est_Values.csv` = 7.1 results per crop-code selection (input of 7.3); `All_Crops.csv` = **one row per crop estimate** (crop + Central / State / Pooled) written by 7.2 – 7.4, replacing `<Crop_Nm>.csv` (owner, 2026-11-29). |
| E9 | 7.2: previous-year estimates and CES had their own box (not on IA.pdf). | Box removed (owner: "remove any table not visible in the pdf"). CES = the 5-year table's CES column (saved as `CES_yield`, `CES_%SE` of that year); 7.3 / 7.4 use this year's CES or the latest of the 5 years before. A changed ICS `yield(%SE)` is saved to that year's row (variance = (Y·%SE/100)²) so the T-test has a previous year from the first year of use. |
| E11 | The 7.1 sheets of all runs of a crop share the crop workbook (owner, 2026-11-29: `<Crop_cd>_<Season_Nm>_<Crop_Nm>.xlsx`, names ending `C_<Crop_Code>`). | `<page> <C\|S\|Comb>_<crop code>`; several codes estimated together → `<CROP_CD>00` (as the Access area sheet), so names stay within 31 characters. Two different part-selections of a crop with 3+ codes would share `…00`. |
| E14 | conf('P) rounds the previous-year % S.E. to 1 decimal for Central (J14) and 2 for State / Pooled (J16, J18). | **As the sheet** (owner: "use same formula"); supersedes E8. |
| E15 | Owner asked for both the Confidential sheet and the IA sheet "before all other sheets". | Order *Confidential, IA, T-test Pooled, T-test Central, T-test State*, then 7.1 sheets. |
| E16 ❓ | Cotton reference workbook, sheet `cal`: for B plots the flags HY, I, F, M, P are read from BD-B columns I–M, which hold F, M, P, crop condition and affected code (B has one weight column fewer) — the ancillary counts mix columns. | Each plot's own columns are used (HY from HY …). On the reference data the ancillary counts therefore differ from the workbook (e.g. HY 100 instead of 91); receipt, yield classes, condition and reasons match. |
| E17 | Cotton T-test sheet: columns E and G (5.71) show a 5-digit variance as ####. | Widened to 7.5 in the saved sheet. Also: the 7 previous-year yield classes of Prev_year_details have 5 labels (D35:H35) — I35, J35 added; the screen shows column J (outside the sheet's print area D2:I42). |
| E18 | Cotton has two CROP_CDs (COTTON_A 12, COTTON_B 55). | Files and rows use the crop code of COTTON_A and the name COTTON (`12_KHARIF_COTTON.xlsx`, All_Crops CROP_CD 12). |
| E19 | Cotton `Prev_year_details` E19 / E20 (Planned / Analysed) are compared with the current planned by conf(p) (blank yield when they differ). | Filled by the app with the current planned / analysed (not typed), so the check always holds. |
| E20 | Plots in the schedules vs the reference: our 2025-26 data has 4 lost (STAGIN 3) and 2 without a schedule where the workbook shows 2 lost and 4 nr. | Status from the schedules (STAGIN / REJ); planned and analysed are the same (110 / 104). |
| E12 | CSV has no cell types; Excel drops leading zeros of codes when it opens `CropWise_District_Area.csv`. | Code columns written as `="0311"` (Excel text formula); the app reads both `="0311"` and `0311`. |
| E13 | T-test sheets in Excel use ROUND (half away from zero); Access-based 7.1 uses half-to-even. | 7.3 uses Excel rounding (`ttest.xround`), 7.1 keeps Access rounding. |
| E10 | ID box of 7.2: owner's label `ID[State_Year_Season_Sample_CropCode(2-digit)]`. | Codes joined by `_`: state code, year, season code, sample code (1 Central, 2 State, 3 Pooled), 2-digit crop code — `33_2025-26_1_3_03`; on screen it follows the YEAR / STATE / SEASON / SAMPLE / CROP boxes (names typed there are turned into codes). |
| E21 | Owner (2026-12-01): no estimate "before all experiments are validated". 7.1 counted harvested-but-not-validated schedules as a warning and left them out (E3). | **7.1 Submit, cotton and 7.2 Submit are refused** while any **received** schedule (Sch20RC7 row, any STAGIN) of the selected season, sample(s) and crop code(s) is not in the validated Sch20RC7 (`data.require_validated` → `NotValidated`): the page shows "Validate all schedules of the selected crop …" with the count per crop code and sample, in red and in a warning box. Not-received schedules (NR) do not block. Also on the 7.1 screens: BD rows with REJ = 1 and Area Sheet districts with EXPT < 4 in red. |
| E7 ❓ | Which areas / units? Access stored district areas typed per selection (hectare or '00 ha). | Typed on the Area Sheet, kept in `CropWise_District_Area.csv` per CROPCODE + DISTRICT (owner, 2026-11-29); only the ratio matters for the yield, absolute units for the T-test area weights. |
| E8 | Conf sheet rounds the previous-year % S.E. to 1 decimal for Central and 2 for State/Pooled. | ~~2 decimals for all~~ — replaced by E14 (as the sheet). |
| F13 ❓ | Which 24 states fill the 4×6 grid? 22 state folders exist in the test data. | Configured by `HOME_ORDER` in `state_info.csv` (auto-filled in import order; editable). |
| F19 | Bilingual headers (`STATE /राज्य संकेतांक`) in Punjab and Haryana Kharif files. | Header = text before `/`. |
| F20 | One Karnataka Kharif row has `STATE = e` / EXPTID `2e030205121`. | Non-numeric UID parts → row rejected with ERROR. |
| F21 | Block 9.1 `AFF` can hold several codes (`3,4`, `4,9`); RC7 `AFFECT` holds the first one. | `AFFECT` = first code; AFF rules look at all codes. |
| F22 | RC7 `QTYG` has float noise (`6.175000000000001` vs WEIGHT `6.175`). | Numbers compare with a tolerance. |
| F23 | Real RC7 ≠ block differences exist (e.g. QTYG 10.26 vs WEIGHT 15.26; CROPCON 2 vs CROPCOND 3). | Reported by M6 `rc7_out_of_sync`; fix by editing in M5 (sync rules update RC7). |
| F24 ❓ | The owner's Master List checks (`test-data/10_ML_checks`) find errors in files that are otherwise usable: Tamil Nadu 28 (district names spelt two ways), Puducherry 60 (RO 332 = Tamil Nadu's RO), and many files have no Hindi columns. | **Report, do not reject** (2026-11-30): all lines go to `Import_ML_errors.csv` per state and to the report window; rows are imported as before. A missing column is one line per file. Rejecting a whole file on these checks would block Puducherry and every file without Hindi names. |
| F25 | Which village name for `VILL_NM`? Block 1 has `SURVVILL` (surveyed village) and `ORGVILL` (original village when the plot was substituted). | `ORGVILL` if filled, else `SURVVILL` — the village the Master List planned. |
| F26 ❓ | `VILL_LGD`: the DGCES mapping has no NSO village code, only names; the same name occurs in several sub-districts, and schedule spellings differ (`NALLANAHALLI` vs `NALLANAHALLY`). | LGD code only for a name found **exactly once** in the state + district, else blank (no guessing): Tamil Nadu 618 of 1,879 names (33 %), Puducherry 8 / 30. Better coverage needs the sub-district in the schedule or a village-code list from the owner. |
| F27 | Module 6 with a Season / Sample / crop selection would, with the old rule (folder rebuilt each run), drop every other schedule from `validated/`. | Only the selection's rows are replaced in `validated/` and `validation_failed.csv`; the rest stays. A run without selection (code / tests) still rebuilds everything. |
| F28 | The window ran off the screen on other PCs: fixed pixel sizes, a 1080 × 700 minimum, fonts in points growing with Windows scaling while paddings and banners did not. | One scale factor for all sizes + scrolling page holders (§5.2). |
| F29 | Module 3 files: one file per season holding Central and State (column `SAMPLE`) was hard to use; the owner wants them apart and named by season name. | `<Season Nm>_<Sample>_CR.csv` / `<Season Nm>_<Sample>_CropWise_CR.csv` per season and sample (Season Nm = `SEASONNAME`, the code when blank). Only the season selected on screen is saved when a tile is clicked (owner, 2026-11-30). |
| F30 | Module 4 files: named after the ticked crops (`Central_NR_03+12.csv`), so the same crop's list sat in several files; empty lists were saved too. | Always one file per crop (`CROP_CD`) and sample — `Central_NR_03_JOWAR.csv` — whatever was ticked; no file for a list without rows (an earlier same-day file of that crop is removed). |
| F31 | Modules 6 and 7 each had their own Season / Sample / Crop controls (dropdowns, a combobox, pre-selected first season and both samples). | One selection panel (`ui/selection_panel.py`): Season radio buttons; Sample radio buttons (M6) or tick boxes (7.1, 7.2); Crop tick boxes with *Select All* / *Clear All* (M6 2-digit, 7.1 4-digit) or radio buttons (7.2 – 7.4, one crop). **Nothing is selected when a page opens.** M6 now needs at least one crop ticked (it no longer reads "none ticked" as all crops — *Select All* does that); 7.2 keeps one crop (radio buttons) because its form is per crop. M4 keeps its dropdown + crop tick boxes (now with *Select All* / *Clear All*). |
| F32 | Follow-up to F31 (owner, 2026-11-30): an empty panel on arrival meant a click before anything could run; 7.1's *Select All* ticked crops that cannot be estimated together. | The panel's `select_first()`: **first season selected on arrival** in Modules 3, 4, 6 and 7.1 – 7.4, plus the first sample in Module 6. Modules 3 and 4 use the panel too (M3 Season only; M4 Season + *All seasons* last + Crop(s) with *Select All* / *Clear All*, at least one crop, "none ticked = all crops" removed). 7.1 has no *Select All* / *Clear All*; ticking a non-cotton code shows only its 2-digit crop's codes (not ticked), unticking all shows every code (`selection.cotton_ticks`). 7.2 – 7.4 say "Not for Cotton". |
| F33 | Owner (2026-11-30): the Master List file name repeated the state already given by its folder (`<State>/MasterList_<State>_<Year>.csv`). | Renamed to **`<State>/ML_<Year>.csv`** — only `config.toml` `[files] masterlist = "ML_{year}.csv"` changes; every reader (`paths.masterlist_file / masterlist_glob / masterlist_year_regex`, `repo.masterlist_years / states_with_masterlist / load_masterlist`, Modules 1 – 7, Home tiles, workspace dropdowns) goes through `core/paths.py`. The state comes from the folder name, so `{state}` is optional in the pattern. Master Lists already imported under the old name must be renamed (done for this installation) or imported again. |
| F34 | Module 8 brief (2026-12-01): NEXP "Where CROP_CD = CROP", CONFAC "from All_Est_Values.csv", then the cleaning script — which works on one ST, renumbers cotton / sugarcane crops and converts every column to a number. | Counted per **season + sample + crop**, the crop **after** the script's merge (55 → 12, 57 → 56, 52 → 14) so a merged crop has one NEXP; CONFAC from the row's estimate (sample, crop code, else 2-digit crop; Combined cotton row; blank CF / RR = 1); one file per season `<Season Nm>_RC7.csv` with the Central then the State rows (owner, 2026-12-01; first built as one file per sample); the imported Sch20RC7 (not the validated copy); output without CROPCODE / UID / TIMESTAMP, and the saved file also without EXPTID / SRL (owner, 2026-12-01); EXPTID kept as text (a state code below 10 would lose its leading zero); YR = 2025 for 2025-26 (start year: the reference RC-7 data of 2024-25 has YR 2024; first built as 2026, Module 2's form). The script's REJ rule (`.where(STAGIN in 1-3, 0).where(REJ == 0, 0)`) sets REJ to 0 on every row, so the 2 rejected TN schedules become 0 and E13 / E14 never blank for REJ = 1 — ported as written; **owner, 2026-12-01: "the cleaning script's REJ rule is meant to set REJ to 0 on every row"** (settled). |
| F35 | Module 8.2 / 8.3 brief (2026-12-01): "reverse engineer" RC7-Y1 … Y13, Tab 8 – 10, Table Y-8(I) – Y-10(I) and Annex-XIX … XXIV of the NSO report workbooks and produce them from RC7.csv "with the same process and sheet layout". | The workbooks' **own formulas** are evaluated (`core/xlcalc.py` + `resources/status_report_model.json.gz`, built by `tools/make_status_report_model.py`); the big row-wise helper sheets are computed natively; inputs from RC7.csv (this and the previous year) and the Master List; layouts copied from the reference sheets. Reproduces Excel's cached values on the reference data. Not RC-7: Annex-XX's two borrowed labels written in. Season 2 (CYS-2 / PYS-2) is always empty (the app reports one season at a time). Rows of empty slots hidden, data rows shown. |
| F37 | Owner (2026-12-01): imported Master List / schedule files were imported again on every click. | After Module 1 / 2 the files imported are **moved to `<drop folder>/_Processed/<YYYY-MM-DD_HHMMSS>/`** (sub-folders kept; a second file of the same name in the same second gets `_1`); the drop folders are read without that sub-folder (`core/inbox.py`; `[folders] processed`). Module 1 moves every file it could read; Module 2 a file whose schedules were all saved (files of a state / year without a Master List stay). A locked file stays with a warning. |
| F38 | Owner (2026-12-01): remove the complete text that contains "Developed by" from every Module 8 output Excel. | The reference sheets' *"Developed by: <author>, …"* lines (256 formula / text cells in the chain) are left out of the templates (`tools/make_status_report_model.py`) and every Module 8 workbook is cleaned again when saved (`report.strip_credits`: cells and header / footer parts containing "developed by", any case). The rows stay (empty). |
| F39 | Owner (2026-12-01): "while landing on a page or after selecting the values in selection pane, if output data already exists for selected combination, then load this data … also allow the user to generate the data again". | Done where a saved result belongs to the selection: **Module 3** (season → `<Season>_<Sample>_CR.csv` / `_CropWise_CR.csv`), **8.1** (`RC7.csv`), **8.2 – 8.4** (`Tables.xlsx`, `Annexures.xlsx`, `Charts.xlsx`: offered with its date and *Open file*; 8.2 – 8.4 show no workbook data on screen any more). The tile always rebuilds. 7.2 already loaded its saved form. Not done: Module 4 (NR is a dated snapshot of what is still not received), Module 6 (validation must see the latest imports), 7.1 / 7.3 / 7.4 (they compute in about a second from the latest validated data and save as they go). |
| F40 | Owner (2026-12-01): Home tiles 70 % in width and height, long names wrapped, font fitted to scaling / resolution / screen; Module 2, 7.1, 7.2: a wide output must not widen the window. | §5 Home and §5.2 point 3. A `DataFrameTable` asks for at most 480 px and scrolls inside; Module 2's "files waiting" path moved to its own wrapped line. |
| F55 | Owner (2026-12-04): Annex-XVII may have as many crops as the CES data received from outside — let the user add as many rows as needed (instead of 10 crop rows). | XVII tab: Master List crops, then rows added with **+ Add crop row** (crop name typed, planned / analysed / CES yield of both years; ✕ removes). Saved in Annex_XVII.csv (`CROP_CD` empty, `CROP_NM`, `CES_YIELD`); loaded back by name (rows of a crop not in this year's Master List also become added rows), so next year they reappear. The sheet gets rows inserted after its 10th crop row with the same formatting; the warning about more than 10 crops is gone. Added rows keep their own CES yield (they have no All_Crops.csv row); Master List crops still share the Annex-XXV CES box. |
| F54 | Owner (2026-12-04): on the Annexures page, four tabs to enter the values of Annex-XVI, XVII, XVIII and XXV — all prepared by hand from outside data; save them in CSV files so next year they need not be typed again but are picked up from the saved files. | `AnnexuresPage` (the F52 grid page merged into it): a notebook with tabs XVI · Training, XVII · Crop-wise response, XVIII · Supervision, XXV · 5-year yields. XVI / XVII / XVIII (`annex_manual.py`) cover the selected and the previous year as the sheets do; saved in `Annex_XVI.csv`, `Annex_XVII.csv`, `Annex_XVIII.csv` of each year's status-report folder (new `[files]` keys, `paths.annex_input_file`), so next year's previous-year rows come from them. Chosen here: Annex-XVII's estimated yield (% S.E.) under CES is the CES yield of Annex-XXV — one value (All_Crops.csv) shown in one shared box on both tabs; % of planned (XVII %age, XVIII total / harvest) computed when writing; layout = the bilingual reference sheets (template sheets added before Annex-XIX, model formulas unchanged); one season per workbook, so the sheets' second-season rows are hidden. |
| F53 | Owner (2026-12-04): no data entry on the Charts screen, for uniformity of Annexures and Charts. | `ChartsPage` back to a plain season page (Generate Charts, Open file / folder, status). The 5-year yields are filled in only on 7.3 Annexures (`_YieldsPage`, `entered in 7.3`); the charts still read them from each year's All_Crops.csv, so Charts always shows what Annex-XXV shows. Status hints for crops without yields now point to 7.3. |
| F52 | Owner (2026-12-04): Annex-XXV is prepared from these CSV files too — the user fills in or edits each crop's values for 5 years first; after submitting, the annexures are prepared. | The 7.4 grid became a shared page base (`_YieldsPage`) used by 7.3 too; `yields.py` now covers every Annex-XXV line (ICS Central / State / Pooled, CES), one grid row per crop line and one column per year (Annex-XXV's own arrangement; 4 lines × 5 years side by side would not fit). 7.3 shows all four lines, 7.4 Pooled and CES. Generate Annexures = check → save (`entered in 7.3`) → Annexures.xlsx. CES is written to every estimate row of the crop, including Central / State rows created in the same save. Each page notes when the other workbook predates the saved values. |
| F51 | Owner (2026-12-04): in 7.4 Charts a crop without data got no chart — enter the 5-year yield estimates of every 2-digit crop of the Master List on the screen, make the charts from them, and save them in the corresponding CSV files so 6.x and 7.x pick them up next time. | Grid on the 7.4 page (`yields.py`): crops of the season (as Annex-XXV) × 5 years × ICS / CES, typed `1000(5.20)` / `NA` as in 6.3. Chosen here: the files are **each year's `All_Crops.csv`** (the files 6.3, 6.4, 6.5 and 7.3 already read the 5-year yields from; ICS on the Pooled row — Combined for cotton — with `SOURCE = entered in 7.4`, CES on every estimate row of the crop); only ICS and CES (what the chart shows) — Central / State yields stay with 6.4; an ICS computed by 6.4 / 6.2 cotton is locked; Generate Charts saves then charts; charts now read the yields from All_Crops.csv instead of Annexures.xlsx (same numbers, 7.3 no longer needed first); 6.5 *ready* counts only computed rows, so a typed current-year yield does not enable it. |
| F50 | Owner (2026-12-04): rename the output folders after the new module numbers and move the files; (file names: owner chose to keep them). | `[artifacts]`: `a06_validation` → **`a06_1_Validation`** (6.1), `a07_Estimates` → **`a06_2_Estimates`** (6.2 – 6.5), `a08_Generated_RC7` → **`a07_Status_Report`** (7). File names unchanged. `[artifacts_renamed]` lists the earlier names; `app.py` calls `paths.migrate_renamed_folders()` at start-up: a folder of an earlier name is renamed (an empty new folder is replaced); when Windows refuses the rename (folder open in Explorer / an editor) its files are moved one by one and the emptied old folders removed; a file in use, or both folders holding files, leaves a warning in the log. This installation: 17 + 14 + 4 files moved (sizes unchanged). The old `a08_RC7/` (layout before 2026-12-01) is not used by the app and was left as it is. |
| F49 | Owner (2026-12-04): move *Validate Schedules* completely to the first sub-module of *Crop Estimates* and number the modules after it accordingly. | Left pane: 2 – 5 as before; **6 Crop Estimates**: 6.1 Validate Schedules, 6.2 Prepare Estimate, 6.3 Information Accompanying, 6.4 T-test, 6.5 Confidential Sheet; **7 Status Report**: 7.1 RC7 Preparation, 7.2 Tables, 7.3 Annexures, 7.4 Charts (`registry.py`; clicking 6 opens 6.1). Code: `m06_validation/` moved into the Crop Estimates package as `validation.py`, `validation_rules.py`, `page_validation.py`; packages renamed `m07_estimates` → `m06_estimates`, `m08_status_report` → `m07_status_report` (tests `test_m06_*`, `test_m07_*`); page titles, messages, docstrings, `done_log.csv` step keys (`6.1` – `6.5`) and the `SOURCE` labels written to `All_Crops.csv` use the new numbers. Chosen here: the **artifact folders keep their names** (`a06_validation`, `a07_Estimates`, `a08_Generated_RC7`) so existing data stays where it is. |
| F48 | Owner (2026-12-04): check whether the glossy / glass theme made the app laggy; replace it with a quick-response glossy theme, else go back to the simple one. | Measured (same real files, 1400 × 900 window, scale 1.0; F47 glass vs the earlier simple theme): start-up 6.2 s vs 1.2 s, Home resize 9.6 s vs 0.24 s, Module 6 resize 5.7 s vs 0.31 s, page switch 241 vs 26 ms. Cause: the 9-slice images had a 2–4 px middle that Tk tiles, i.e. thousands of transparent draws per card / tile. Kept the glossy look, rebuilt the images (`theme._rounded`, `MIDDLE = 256`, gloss in the borders, row-wise building, element `width/height` = borders): start-up 1.25 s, page switch 26 ms, full repaint 91 vs 87 ms, resize 0.31–0.36 s vs 0.24–0.32 s (also checked at 150 %). |
| F47 | Owner (2026-12-04): glossy / glass theme on an agricultural pastel palette; no description text on any page; Home cards *x/y states with ML* and *z experiments*; delete the Master Lists of chosen states for the year; delete rows in 1.2 / 1.3; Module 2 shows imported schedules on arrival; Module 3 does not show its saved register on arrival; Module 5 *View Schedule* always visible; Module 6 / 7.1 – 7.4 do not offer again a crop done for the same inputs (7.4: by season, until 7.3 output changes); *Open estimates folder* always enabled, creating the folder. | §5, §5.1, Modules 1.2, 1.3, 2, 3, 5, 6, 7. Chosen here: theme images generated in code (`theme._rounded`, 9-slice, no image files); y = rows of state_info.csv, z = rows of every Master List of **all years**; deleting a Master List removes only `ML_<year>.csv` (asked twice); a row moved since shown stops a row delete; *done* = fingerprint of the input rows without write-time columns + output file / sheets still there (`core/done_log.py`, `done_log.csv` in a06 and in each a07 season folder); Module 6 records a crop only when all its schedules passed and **hides** done crops, 7.x **grey them out**; 7.3 / 7.4 keyed by season only (their pages have no sample); cotton not locked; the Module 5 button is in a fixed footer outside the scrolled page. |
| F46 | Owner (2026-12-03): no description text in the Home boxes Import Master List / Edit Districts / Edit Crops; every box as wide as its content, no extra space; 1.3 gets a Season dropdown before Submit. | Home top row: the cards packed left without expand (Year card unchanged; *Open input folder* beside the import tile); boxes as high as the Year card, buttons at the bottom. 1.3: seasons = crop_info.csv ∪ the state's Master Lists (state code → STATENAME of state_info.csv → its Master List folder), name from the newest year; Submit needs state and season; `crop_rows(state, season)`, `new_crop(state, season)`. A row saved with another SEASON leaves the shown list (it is in that season). |
| F45 | Owner (2026-12-02): 1.2 and 1.3 on the Home page right of the *Import Master List* box — that box smaller, two boxes side by side for 1.2 and 1.3; after a state is picked the workspace without Module 1, as before. | Home: three boxes sharing the width (Import Master List as before: import + report window, *Open input folder*; Edit Districts / Edit Crops open their editor in a window of its own — a table and a form do not fit in a box). Registry, workspace and `components.report_dialog` back as before F44 (no Module 1 heading, no `needs_state`, no `open_module`); `page_import.py` removed. Kept from F44: `edit_info.py`, `page_edit.py`, the shaded read-only fields. |
| F44 | Owner (2026-12-02): Module 1 renamed *Master List* with sub-modules 1.1 Import Master List (the working Module 1 moved there), 1.2 Edit Districts, 1.3 Edit Crops (State code → Submit → the state's rows; edit / add a row; Save enabled when no field is blank (1.2) / CROPCODE filled (1.3); a row repeating DIST_LGD or STATE + DISTRICT (1.2), STATE + SEASON + CROPCODE + CROPNAME + CROP_CD + CROP_NM (1.3) in the whole file is refused on screen; saved rows get a timestamp). | Registry heading `1` + `1.1 – 1.3`; Home's import card replaced by a *Master List* tile opening the workspace at Module 1 even without a State (state-bound modules disabled until one is chosen, `ModuleSpec.needs_state`). Chosen here: the editable columns as listed, plus `DIST` / `DIST_LGD` for a new row and `DIST_LGD` for a row that has none; the column is `TIMESTAMP`; codes / numbers validated; a row moved since it was shown is not overwritten; rows saved on screen survive `tools/make_district_info.py` / `add_district_lgd.py`. Open: the 4 Uttarakhand rows sharing a DIST_LGD cannot be saved under the rule. |
| F43 | Owner (2026-12-02): Module 1 — a row without `DIST_LGD` gets it from `district_info.csv` (STATE + DISTRICT); a row with `DIST_LGD` or STATE + DISTRICT must match `SHORTSTATE, STATENAME, HSTATENAME, ROCODE, RONAME, HRONAME, SROCODE, SRONAME, HSRONAME, DISTRICTNAME, HDISTRICTNAME` of district_info.csv, else the row is not imported and the error goes to `Import_ML_errors.csv`. | Module 1 step 5 (`district_mismatches`). Chosen here: names compare ignoring case, spaces, invisible characters and Unicode form (`codes.name_key`; otherwise 7,340 UP rows spelt `UTTARPRADESH` and Hindi names that look the same would fail) — district_info.csv groups spellings with the same key; a blank cell is not a mismatch (blanks are already reported); a `DIST_LGD` found in district_info.csv picks the district, so STATE / DISTRICT are compared too; a code shared by two districts is not used to find one. Effect on this installation's files: 3,576 of 88,476 rows left out (Karnataka 34 %), the owner to correct district_info.csv or the Master Lists. |
| F42 | Owner (2026-12-02): `district_info.csv` with the columns `STATE, STATE_SHORT, STATE_NM, STATE_HNM, RO, RO_NM, RO_HNM, SRO, SRO_NM, SRO_HNM, DIST, DIST_NM, DIST_HNM` mapped from the Master List columns `STATE, SHORTSTATE, STATENAME, HSTATENAME, ROCODE, RONAME, HRONAME, SROCODE, SRONAME, HSRONAME, DISTRICT, DISTRICTNAME, HDISTRICTNAME` of the files in `Import_MasterList`, then `DIST_LGD` from `LGD_Sheet(F).xlsx`; dependent code on the new names. | `tools/make_district_info.py` (re-runnable) rebuilds the file — 624 districts from the 41 workbooks, the same keys and LGD codes as before; the most used value wins, chosen per level (state / RO / SRO / district) so one office is spelt one way; 10 DIST_NM now differ from the earlier file (most used over all files now, e.g. 08/30 Kota → KOTA, 29/17 CHICKMAGALURU → CHIKMAGALUR). Some Master Lists disagree on codes, not only spellings: districts 03/06, 03/20, 29/23, 29/25 are under two SROs (the most used kept), and SRO 1810 is named GUWAHATI and SILCHAR — listed by the tool for the owner to check. Module 1 and `lookups` use `STATE + DIST` as the key; Module 1 adds new districts with all columns. Other modules never read the file. |
| F41 | Owner (2026-12-02): a `DIST_LGD` column in the Master List, looked up on STATE + DISTRICT in sheet *Final* of `LGD_Sheet(F).xlsx` (`DISTRICT_LGD`), kept in `district_info.csv` and imported from there; last three columns `DIST_LGD, VILL_LGD, VILL_NM`. | `tools/add_district_lgd.py` writes `DIST_LGD` into `district_info.csv` (codes compared 2-digit; a key repeated in the sheet must give one code — the 4 repeats agree; conflicting keys would be skipped and listed); Module 1 copies it into every row it saves. The Master Lists already imported get the column at their next import. |
| F36 | 8.3 brief: "create Annex-XXIV … Yield and %SE in ICS Central, State, Pooled/Combined and CES … latest five years", and 8.4 reads "Annex-XXIV" — but in the reference Annex-XXIV is the experiments-by-delegated-persons table (also to be reverse engineered) and the ICS vs CES yield table is **Annex-XXV(S1)**. | Both kept: Annex-XIX … XXIV as the reference; the yield table in the Annex-XXV layout, sheet **Annex-XXV** (`report.YIELD_SHEET`); 8.4 reads it. CES and ∆% in the crop's merged boxes (∆% = POOLED ONLY). **Owner, 2026-12-01: the ICS vs CES yield sheet is "Annex-XXV", its template the reference "Annex-XXV" sheet** (settled). The reference folder has a sheet named exactly *Annex-XXV* only in the English books (`1Annexures.xlsx` with typed Puducherry 2015-16 values, `1Annexures(Eng).xlsx` linked to a *Common* sheet); the bilingual book that Annex-XIX … XXIV come from holds the same table — same 12 columns, row blocks and ∆% (POOLED ONLY) — as *Annex-XXV(S1)*, so that bilingual layout stays the template. |

---

## 9. Module status

| Module | Design | Code | Tests |
|---|---|---|---|
| Core (`config.toml`, `paths, years, codes, uid, csv_store, repo, lookups, schedule_rules, report`) | ✅ | ✅ | ✅ |
| Home page + workspace shell + registry (tkinter); screen-size scaling + scrolling pages (§5.2) | ✅ | ✅ | smoke-tested; screenshots at factor 0.85 / 1.0 / 1.37 |
| M1.1 Import Master List (`<State>/ML_<Year>.csv` + Master List checks, `Import_ML_errors.csv`, DIST_LGD from district_info.csv, which has the state / RO / SRO / district columns of the Master Lists — rows differing from it not imported; VILL_NM / VILL_LGD columns; imported files → `_Processed/`) | ✅ | ✅ | ✅ + all sample files |
| Home cards (*x/y states with ML*, *z experiments*) + Delete Master List (F47); glass / pastel theme | ✅ | ✅ | ✅ + screenshots at 100 / 125 / 150 % |
| M1.2 Edit Districts / M1.3 Edit Crops (Home boxes → own window; 1.3 by state + season; district_info.csv / crop_info.csv, one row edited at a time, several deleted, duplicate checks, TIMESTAMP) | ✅ | ✅ | ✅ smoke-tested on the real files (read only) |
| M2 Import Schedules (mdb) + village name / LGD code in the Master List; imported files → `_Processed/`; imported schedules shown on arrival | ✅ | ✅ | ✅ + sample `.mdb` |
| M2 Import Schedules (Excel) | ⏸ later | stub | — |
| M3 Control Register (Season panel; Central / State tables saved per season and sample; built on the page, not shown on arrival — F47) | ✅ | ✅ | ✅ |
| M4 Generate NR (season and crop filters; one file per crop and sample, none when empty) | ✅ | ✅ | ✅ |
| M5 View / Edit / Export | ✅ | ✅ | ✅ |
| Module order (F49): Validate Schedules = 6.1 of Crop Estimates; Status Report = 7 | ✅ | ✅ | ✅ |
| M6.1 Validate Schedules (selection panel: season / sample / crops; crops validated for unchanged inputs hidden — F47) | ✅ | ✅ | ✅ |
| M6 Crop Estimates — 6.2 Prepare Estimate (only when every received schedule is validated; REJ = 1 and EXPT < 4 in red) | ✅ | ✅ | ✅ + Access final tables 151/151, district figures 86/101 |
| M6 — done crops locked in 6.2 – 6.5 until their inputs change (`done_log.csv`, F47) | ✅ | ✅ | ✅ |
| M6 — 6.3 Information Accompanying · 6.4 T-test · 6.5 Confidential Sheet | ✅ | ✅ | ✅ (T-test sheets = workbook numbers and layout, single- and double-fold; 6.3 form and sheet laid out as IA.pdf; conf('P) formulas and layout; one workbook per crop; All_Crops.csv round trip) |
| M6 — cotton (all of Module 6 from 6.2, 2- / 4-picking) | ✅ | ✅ | ✅ (every statistic of the reference workbook's sheet Cotton and the counts of info(p); flow test with files) |
| M6 — Kerala whole-year crops | ⏸ later (brief) | refused with a message | — |
| Launcher — double-click start on any PC / folder (`Krishi-Soft.cmd`, `tools/launch.ps1`) | ✅ | ✅ | ✅ tested in a moved folder with spaces / parentheses, a half-deleted environment, a deep path, the real folder |
| M7.1 RC7 Preparation (NEXP / NEXNR / CONFAC + RC7 cleaning script, `<Season>/RC7.csv` without EXPTID / SRL; saved file shown on arrival) | ✅ | ✅ | ✅ cleaning = script on all TN rows |
| M7.2 Tables (RC7-Y1 … Y13, Tab 8 – 10, Table Y-8(I) – Y-10(I); reference formulas evaluated; no data on screen) | ✅ | ✅ | ✅ = Excel's values on the reference data; fields = reference sheets |
| M7.3 Annexures (Annex-XIX … XXIV + Annex-XVI / XVII / XVIII / XXV filled in / corrected on four tabs first and saved in CSV files of each year — F52, F54) | ✅ | ✅ | ✅ = Excel's values on the reference data; fields = reference sheets |
| M7.4 Charts (ICS vs CES yield trend per crop from each year's All_Crops.csv — yields filled in on 7.3; no data entry, no chart on screen — F53) | ✅ | ✅ | ✅ |

**Next**: further modules when the owner provides their details; Module 6 for Kerala whole-year crops; Excel
schedule import.

---

## 10. Running & testing

```powershell
.venv\Scripts\activate
pip install -r requirements.txt      # pandas openpyxl pyodbc lxml pytest  (tkinter ships with Python)
python app.py                        # folders/files from config.toml
```

**Double-click start — any folder, any Windows PC**: double-click **`Krishi-Soft.cmd`** in the project folder
(or the `Krishi-Soft.lnk` shortcut with the leaf icon next to it). Nothing else is needed: the launcher
`tools/launch.ps1` (Windows PowerShell, part of every Windows) checks, and only when something is missing does:

1. **Python** — uses an installed Python 3.11+ with tkinter (py launcher, PATH, `%LOCALAPPDATA%\Programs\Python`,
   `Program Files`; virtual environments are skipped); none → downloads Python 3.13.9 from python.org and installs
   it **for this Windows user only** (no administrator rights, nothing added to PATH, internet needed once);
2. **environment** — a venv in `%LOCALAPPDATA%\KrishiSoft\env-<id of the project folder>`, **outside** the project
   folder: a short path (package files never pass Windows' 260-character limit, however deep the folder is) and
   never copied with the project. Re-created when missing, broken, made for another folder or PC, or when
   `requirements.txt` changed (`krishi_setup.txt` in it records folder, PC and the requirements' SHA-256);
3. **packages** — `pip install -r requirements.txt` (internet needed);
4. **shortcut** — `Krishi-Soft.lnk` in the project folder refreshed (icon, runs `Krishi-Soft.cmd` minimised);

then starts `pythonw app.py` (no console window; the console shows only during set-up, ~40 s; later starts
~1 s). Set-up output goes to `logs\launcher.log`; a start-up error of the app appears in a message box and in
`logs\krishi_soft.log`. A **Desktop** shortcut: `powershell -ExecutionPolicy Bypass -File tools\create_shortcut.ps1`
(it also runs `Krishi-Soft.cmd`, so it keeps working after a move). Not installed by the launcher: the
*Microsoft Access Database Engine* (ODBC driver for importing `.mdb` schedules, Module 2 — needs administrator
rights; most PCs with MS Office have it) and Microsoft Excel (only for *Save Estimate PDF*).

**Claude Code sessions in the repository** (to resume a development session on another computer): Claude Code
reads sessions only from `<user>\.claude\projects\<project path>\`. The project hook in `.claude/settings.json`
(*Stop*: after every reply) copies the current session into `.claude-sessions\<session id>.jsonl.gz`
(`tools/claude_sessions.py save`, gzip, only when changed). On another computer, after `git pull`:

```powershell
python tools\claude_sessions.py restore     # puts the saved sessions where Claude Code looks
claude --resume <session id>                # python tools\claude_sessions.py list shows the ids
```

A session file is the full conversation (including account details); the repository is public on GitHub.

```powershell
pytest                               # 92 tests, ~40 s
```

Once per installation (or when the owner's DGCES mapping changes): `python tools\make_lgd_villages.py` writes
`artifacts/a00_common_db/lgd_villages.csv.gz` (kept in git) for Module 2's village LGD codes.

Workflow: put Master List workbooks in `Import_MasterList/` → Home → *Import Master List* →
pick Year → click a state → put `.mdb` files in `Import_Schedules/` → Module 2 → Modules 3–5 → 6.1 Validate Schedules → 6.2 – 6.5 → 7.

Tests (`tests/`) each run on a temporary `config.toml` and folders, with small fixtures (a few Master
List rows, a tiny RC7/blocks set). They cover UID/year/code helpers, config-driven paths, sheet/year
checks and timestamp-preserving re-import, Control Register counts, NR selection, search / edit-sync /
Word export, validation output and each rule.
