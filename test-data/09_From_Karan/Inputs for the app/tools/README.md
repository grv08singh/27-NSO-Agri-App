# tools/ — checks and helpers for developing the app

Run from anywhere (`python tools/<tool>.py …` from `03_Agri_App`). The Python tools import the app's code through
`_app.py` (no fixed paths). Results go to `tools/_out/` (not kept in git). None of them changes the app's data; old
Access files are opened only as copies in `tools/_out/copies/`. Windows only for the PowerShell / Access / Excel ones.

## Checking the app against the old tools

| Tool | What it checks | Last result (2026-11) |
|---|---|---|
| `check_estimates.py ["TAMIL NADU" "Tamil Nadu"] [ESTIMATE.accdb]` | 5. Estimates vs the estimates stored in the old `ESTIMATE.accdb` (default: the repo's `01_estimate_files/ASSOFTWARE/ESTIMATE.accdb`), district by district | Tamil Nadu: 47 of 61 identical (the rest: plot data changed since) |
| `check_ytables_vs_old.py <old report folder>` | 8. Annexures Y-tables vs the old Excel set (e.g. `Old\Annexure\BIHAR(K24)Hindi` — not in the repo) | Bihar K24: 2 differences in 1,464 cells, R24: 1 in 1,830 — the old Excel's own slips |
| `make_annexures.py STATE YEAR Kharif\|Rabi [Bi,Hi,Eng]` | makes the annexure books of one report into `tools/_out/annexures/` | ~0.5 s per book |
| `check_annexures.py STATE YEAR Kharif\|Rabi` | the numbers of that book vs the engine's Annex XIX–XXIV | every engine number present (TN, Bihar; Kharif, Rabi) |

## Speed and screen size

| Tool | What |
|---|---|
| `timing.py [YEAR] [STATE CODE …]` | open a state, show each module, refresh each module — run on the REAL data folder |
| `screenshots.py W H [YEAR] [STATE CODE]` | every page at W × H (set `QT_SCALE_FACTOR=1.25` for Windows 125 %) + each page's minimum width |

## Reading old Access / Excel tools

| Tool | What |
|---|---|
| `dump_access.py <file.mdb\|accdb>` | tables (rows, columns), queries (SQL), forms, reports → `tools/_out/access/<name>.txt` |
| `access_export.ps1 <db COPY> <outdir>` | forms / reports / VBA / macros as text (Access `SaveAsText`, macros not run) — give it the copy made by `dump_access.py` (`tools/_out/copies/…`) |
| `access_summary.py <export folder>` | from that export: record sources, captions, control sources, events, VBA |
| `access_buttons.py <export folder> [form …]` | what each form button does (embedded macros / VBA) and its data controls |
| `dump_excel.py <out.txt> <file> …` | every sheet of .xls / .xlsx: values, and formulas with their cached results |

## Looking at Excel output as printed pages

| Tool | What |
|---|---|
| `excel_pages.ps1 <workbook> <outdir>` | prints each sheet to PDF with Excel, then to PNG pages — compare with the office printout page by page |
| `pdf2png.ps1 <pdf> <outdir> [first] [last] [width]` | PDF pages to PNG (Windows' own PDF renderer, nothing to install) |

`powershell -ExecutionPolicy Bypass -File tools\<tool>.ps1 …` for the PowerShell ones.
