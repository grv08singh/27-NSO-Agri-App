"""Pages of 7.2 Tables, 7.3 Annexures and 7.4 Charts: the Season panel of Module 6.1 (first season selected on
arrival) + one Generate tile + Open file + Open folder, and a status line. The workbooks are not shown on the
screen (owner): the status says which file is saved, when, and the warnings of the last run.

On arrival and whenever a season is chosen, a workbook saved before for that season is found and offered
(Open file) without generating it again; the Generate tile always builds it again from the latest data."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from krishi_soft.core import paths
from krishi_soft.modules.m07_status_report import annex_manual, charts, inputs, rc7, report, yields
from krishi_soft.ui.components import open_file, open_folder, show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.scaling import px
from krishi_soft.ui.selection_panel import SelectionPanel

NL = "\n"


class _SeasonPage(ModulePage):
    tile = ""
    running = ""

    def __init__(self, master, app):
        super().__init__(master, app)
        self.season_names: dict[str, str] = {}
        bar = ttk.Frame(self)
        bar.pack(anchor="w", fill="x")
        self.panel = SelectionPanel(bar, samples=None, crops=None, on_change=self._find_saved)
        self.panel.pack(side="left", fill="y", padx=(0, 14))
        acts = ttk.Frame(bar)
        acts.pack(side="left", fill="y")
        tile_button(acts, self.tile, self._run).pack(anchor="w", fill="x")
        row = ttk.Frame(acts)
        row.pack(anchor="w", fill="x", pady=(8, 0))
        self.file_btn = ttk.Button(row, text="Open file", state="disabled", command=lambda: open_file(self._file()))
        self.file_btn.pack(side="left")
        self.open_btn = ttk.Button(row, text="Open folder", state="disabled", command=self._open_folder)
        self.open_btn.pack(side="left", padx=(8, 0))
        self.status = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(950))
        self.status.pack(anchor="w", fill="x", pady=(10, 0))
        self.refresh()

    def _target(self, state: str, year: str, season_name: str) -> Path:
        raise NotImplementedError

    def _job(self, state: str, year: str, season: str):
        raise NotImplementedError

    def _done_text(self, res) -> str:
        return f"Saved {res.path.name} in {res.path.parent}"

    # ---------------------------------------------------------------- context
    def refresh(self) -> None:
        seasons = rc7.seasons(self.state, self.year) if self.state and self.year else []
        self.season_names = dict(seasons)
        self.panel.set_seasons([(code, f"{code} · {name}" if name else code) for code, name in seasons])
        self.panel.select_first()
        self._find_saved()

    def _season_name(self) -> str:
        code = self.panel.season()
        return self.season_names.get(code, "") or code

    def _file(self) -> Path:
        return self._target(self.state, self.year, self._season_name())

    def _open_folder(self) -> None:
        open_folder(paths.status_report_dir(self.state, self.year, self._season_name()))

    def _find_saved(self) -> None:
        """The season's workbook when it was saved before: offered as it is (no new run)."""
        have = bool(self.panel.season() and self.state and self.year) and self._file().exists()
        for b in (self.file_btn, self.open_btn):
            b.configure(state="normal" if have else "disabled")
        if not self.panel.season():
            self.status.configure(text=f"Select a season, then {self.tile}.", style="Sub.TLabel")
        elif have:
            f = self._file()
            when = datetime.fromtimestamp(f.stat().st_mtime)
            self.status.configure(style="StatusOk.TLabel", text=(
                f"{f.name} of {self._season_name()} was saved on {when:%d-%m-%Y %H:%M} in {f.parent} — Open file to "
                f"see it, or {self.tile} to build it again from the latest data."))
        else:
            self.status.configure(text=f"No {self._file().name} saved for this season yet — {self.tile}.",
                                  style="Sub.TLabel")

    def _run(self) -> None:
        season = self.panel.season()
        if not season:
            show_error(self.title, ValueError("No season found in the Master List of this state"))
            return
        state, year = self.state, self.year

        def done(res, err):
            if err:
                show_error(f"{self.tile} failed", err)
                return
            for b in (self.file_btn, self.open_btn):
                b.configure(state="normal")
            self.status.configure(text=self._done_text(res) + (NL + NL.join(res.warnings) if res.warnings else ""),
                                  style="StatusError.TLabel" if res.warnings else "StatusOk.TLabel")
            self._after_run(res)
        if self._before_run() is False:
            return
        self.app.run_task(self.running, lambda _p: self._job(state, year, season), done)

    def _before_run(self) -> bool | None:
        """Hook: return False to stop the run (e.g. typed values that cannot be read)."""
        return None

    def _after_run(self, res) -> None:
        """Hook: called on the screen after a successful run."""


class TablesPage(_SeasonPage):
    title = "Module 7.2 — Tables"
    subtitle = ("RC7-Y1 … RC7-Y13, Tab 8 / 9 / 10 and Table Y-8(I) / Y-9(I) / Y-10(I) of the season, calculated "
                "from 7.1's RC7.csv (this year and the previous one) exactly as the NSO report workbooks do, in "
                "their layout; saved as Tables.xlsx.")
    tile = "Generate Tables"
    running = "Generating Tables…"

    def _target(self, state, year, season_name):
        return paths.tables_file(state, year, season_name)

    def _job(self, state, year, season):
        return report.generate_tables(state, year, season)

    def _done_text(self, res):
        return f"Saved {res.path.name} ({len(res.sheets)} sheets) in {res.path.parent}"


class AnnexuresPage(_SeasonPage):
    """7.3: under the tile four tabs of the annexures prepared by hand from outside data — Annex-XVI (training),
    XVII (crop-wise CES response), XVIII (supervision) for the selected and the previous year, and XXV (ICS / CES
    yields of the 5 years) — filled from their saved CSV files; Generate Annexures checks and saves what was typed
    (annex_manual.py, yields.py), then prepares Annexures.xlsx (owner, 2026-12-04, F51 – F54)."""
    title = "Module 7.3 — Annexures"
    subtitle = ("Annex-XIX … Annex-XXIV (bilingual) calculated from 7.1's RC7.csv of this and the previous year as "
                "the NSO annexure workbooks do, + Annex-XVI, XVII, XVIII and XXV from the values on the tabs below; "
                "saved as Annexures.xlsx.")
    tile = "Generate Annexures"
    running = "Saving values and generating Annexures…"
    SOURCE = "entered in 7.3"                         # SOURCE of the typed ICS rows in All_Crops.csv
    TABS = (("XVI", "Annex-XVI · Training"), ("XVII", "Annex-XVII · Crop-wise response"),
            ("XVIII", "Annex-XVIII · Supervision"), ("XXV", "Annex-XXV · 5-year yields"))

    def __init__(self, master, app):
        self.table: yields.YieldTable | None = None
        self.manual: annex_manual.ManualTable | None = None
        self.vars: dict[tuple, tk.StringVar] = {}             # yields (crop, year, line) / annex (annex, year, crop, field)
        self.entries: dict[tuple, ttk.Entry] = {}
        self.added_rows: list[str] = []                       # Annex-XVII rows added for crops of the CES data
        self.book = None
        self.tabs: dict[str, ttk.Frame] = {}
        self._changes: tuple[dict, dict] = ({}, {})
        self._run_season_name = ""
        super().__init__(master, app)
        ttk.Label(self, text="Annexures prepared from outside data", style="Section.TLabel").pack(anchor="w",
                                                                                             pady=(14, 2))
        ttk.Label(self, style="Sub.TLabel", wraplength=px(950), justify="left",
                  text="Fill in or correct the values of this year and the previous year: a number, NA, or a yield as "
                       "1000(5.20) with % S.E. Shaded ICS yields are estimates of Module 6 (6.4). Generate Annexures "
                       "saves them in CSV files of each year — Annex_XVI.csv, Annex_XVII.csv, Annex_XVIII.csv in the "
                       "status-report folder, the yields in All_Crops.csv — so next year they are filled in from "
                       "there; then it prepares the annexures.").pack(anchor="w", fill="x")
        self.book = ttk.Notebook(self)
        self.book.pack(anchor="w", pady=(8, 0))
        for key, text in self.TABS:
            f = ttk.Frame(self.book, style="Card.TFrame", padding=px(10))
            self.book.add(f, text=text)
            self.tabs[key] = f
        self.book.bind("<<NotebookTabChanged>>", lambda _e: self._fit_tab())
        self._load_values()

    # ---------------------------------------------------------------- the tabs
    def _find_saved(self) -> None:
        super()._find_saved()
        self._load_values()

    def _fit_tab(self) -> None:
        """The notebook as tall as the selected tab (not the tallest one)."""
        if self.book is None or not self.book.select():
            return
        tab = self.book.nametowidget(self.book.select())
        tab.update_idletasks()
        self.book.configure(height=tab.winfo_reqheight(), width=max(t.winfo_reqwidth() for t in self.tabs.values()))

    def _entry(self, master, key, value: str, width: int = 12, locked: bool = False, var=None,
               justify: str = "right") -> ttk.Entry:
        if var is None:
            var = self.vars.setdefault(key, tk.StringVar(value=value))
        e = ttk.Entry(master, width=width, justify=justify, textvariable=var)
        if locked:
            e.configure(state="readonly")
        self.entries[key] = e
        return e

    def _load_values(self) -> None:
        if self.book is None:
            return
        for f in self.tabs.values():
            for w in f.winfo_children():
                w.destroy()
        self.vars.clear()
        self.entries.clear()
        self.table = self.manual = None
        season = self.panel.season()
        if not (season and self.state and self.year):
            return
        try:
            ctx = inputs.context(self.state, self.year, season)
            self.table = yields.load(self.state, self.year, season)
            self.manual = annex_manual.load(self.state, self.year, season, ctx)
            self.added_rows = list(self.manual.added)
        except ValueError as e:
            for f in self.tabs.values():
                ttk.Label(f, text=str(e), style="CardSub.TLabel").grid(row=0, column=0)
            return
        self._yields_tab(self.tabs["XXV"])                   # first: XVII shares its CES boxes
        self._xvi_tab(self.tabs["XVI"])
        self._xvii_tab(self.tabs["XVII"])
        self._xviii_tab(self.tabs["XVIII"])
        self.after_idle(self._fit_tab)

    def _head(self, g, row: int, col: int, text: str, title: bool = False, **kw) -> None:
        ttk.Label(g, text=text, style="CardTitle.TLabel" if title else "CardSub.TLabel", wraplength=px(120),
                  justify="center").grid(row=row, column=col, padx=2, pady=(0, 2), **kw)

    def _year_rows(self, g, annex: str) -> None:
        """XVI / XVIII: one row per year (selected, previous), one column per field."""
        t = self.manual
        fields = annex_manual.FIELDS[annex]
        self._head(g, 0, 0, "Year", title=True, sticky="w")
        for j, (_, label) in enumerate(fields):
            self._head(g, 0, 1 + j, label, sticky="s")
        for i, y in enumerate(t.years):
            ttk.Label(g, text=y, style="Card.TLabel").grid(row=1 + i, column=0, sticky="w", padx=(0, 10))
            for j, (f, _) in enumerate(fields):
                key = (annex, y, "", f)
                text = f in annex_manual.TEXT_FIELDS
                self._entry(g, key, t.values[key], width=22 if text else 12, justify="left" if text else "right").grid(
                    row=1 + i, column=1 + j, padx=1, pady=1)

    def _xvi_tab(self, g) -> None:
        self._year_rows(g, "XVI")
        ttk.Label(g, style="CardSub.TLabel", text="Training of primary workers during the two years.").grid(
            row=3, column=0, columnspan=8, sticky="w", pady=(8, 0))

    def _xviii_tab(self, g) -> None:
        self._year_rows(g, "XVIII")
        ttk.Label(g, style="CardSub.TLabel", wraplength=px(420), justify="left",
                  text="Experiments under CES supervised by the statistical agency; the % of the planned experiments "
                       "is added in the workbook.").grid(row=3, column=0, columnspan=4, sticky="w", pady=(8, 0))

    def _xvii_tab(self, g) -> None:
        """Master List crops (CES yield = the Annex-XXV CES box), then the rows added for crops of the CES data
        (name, values and yield typed here; remove with x) and the Add crop row button (owner, F55)."""
        t, m = self.table, self.manual
        self._head(g, 0, 0, "Crop", title=True, sticky="w")
        for b, y in enumerate(m.years):
            self._head(g, 0, 1 + 3 * b, y, title=True, columnspan=3)
            for j, label in enumerate(("Planned", "Analysed", "CES yield (% S.E.)")):
                self._head(g, 1, 1 + 3 * b + j, label)
        r = 2
        for c in t.crops:
            ttk.Label(g, text=f"{c.crop_cd} · {c.name}", style="Card.TLabel").grid(row=r, column=0, sticky="w",
                                                                                   padx=(0, 10))
            for b, y in enumerate(m.years):
                for j, f in enumerate(("PLANNED", "ANALYSED")):
                    key = ("XVII", y, c.crop_cd, f)
                    self._entry(g, key, m.values[key]).grid(row=r, column=1 + 3 * b + j, padx=1, pady=1)
                ces = (c.crop_cd, y, yields.CES)              # the same box as on the Annex-XXV tab
                self._entry(g, ("XVII-CES",) + ces, "", var=self.vars[ces]).grid(row=r, column=3 + 3 * b, padx=1,
                                                                                 pady=1)
            r += 1
        for rid in self.added_rows:
            key = ("XVII", "", rid, annex_manual.NAME)
            self._entry(g, key, m.values.get(key, ""), width=18, justify="left").grid(row=r, column=0, sticky="w",
                                                                                     padx=(0, 10))
            for b, y in enumerate(m.years):
                for j, f in enumerate(("PLANNED", "ANALYSED", annex_manual.CES)):
                    k = ("XVII", y, rid, f)
                    self._entry(g, k, m.values.get(k, "")).grid(row=r, column=1 + 3 * b + j, padx=1, pady=1)
            ttk.Button(g, text="✕", width=3, command=lambda rid=rid: self._remove_row(rid)).grid(
                row=r, column=7, padx=(6, 0))
            r += 1
        ttk.Button(g, text="+ Add crop row", command=self._add_row).grid(row=r, column=0, sticky="w", pady=(6, 0))
        ttk.Label(g, style="CardSub.TLabel", wraplength=px(700), justify="left",
                  text="Experiments under CES planned and analysed (the % is added in the workbook). For the Master "
                       "List crops the CES yield is the CES line of the Annex-XXV tab — one value, shown on both tabs. "
                       "Add a row for every other crop of the CES data received: type its name in the first box; "
                       "✕ removes the row when the annexures are generated.").grid(
            row=r + 1, column=0, columnspan=8, sticky="w", pady=(8, 0))

    def _rebuild_xvii(self) -> None:
        for w in self.tabs["XVII"].winfo_children():
            w.destroy()
        self._xvii_tab(self.tabs["XVII"])
        self.after_idle(self._fit_tab)

    def _add_row(self) -> None:
        self.added_rows.append(self.manual.add_row())
        self._rebuild_xvii()
        self.entries[("XVII", "", self.added_rows[-1], annex_manual.NAME)].focus_set()

    def _remove_row(self, rid: str) -> None:
        for k, var in self.vars.items():
            if len(k) == 4 and k[0] == "XVII" and k[2] == rid:
                var.set("")                                   # an added row without a name is not saved
        self.added_rows.remove(rid)
        self._rebuild_xvii()

    def _yields_tab(self, g) -> None:
        t = self.table
        self._head(g, 0, 0, "Crop", title=True, sticky="w")
        for j, y in enumerate(t.years):
            self._head(g, 0, 2 + j, y, title=True)
        r = 1
        for c in t.crops:
            ttk.Label(g, text=f"{c.crop_cd} · {c.name}", style="Card.TLabel").grid(
                row=r, column=0, rowspan=len(yields.LINES), sticky="nw", padx=(0, 10), pady=(6, 0))
            for line in yields.LINES:
                label = "CES" if line == yields.CES else f"ICS {line}"
                ttk.Label(g, text=label, style="CardSub.TLabel").grid(row=r, column=1, sticky="w", padx=(0, 6))
                for j, y in enumerate(t.years):
                    key = (c.crop_cd, y, line)
                    self._entry(g, key, t.values.get(key, ""), locked=key in t.locked).grid(
                        row=r, column=2 + j, padx=1, pady=1)
                r += 1
            ttk.Separator(g).grid(row=r, column=0, columnspan=2 + len(t.years), sticky="ew", pady=3)
            r += 1
        if not t.crops:
            ttk.Label(g, text="No crop of this season in the Master List.", style="CardSub.TLabel").grid(
                row=1, column=0, columnspan=7, sticky="w")

    # ---------------------------------------------------------------- run: check, save, make
    def _typed(self) -> tuple[dict, dict]:
        ylds = {k: v.get() for k, v in self.vars.items() if len(k) == 3}
        manual = {k: v.get() for k, v in self.vars.items() if len(k) == 4}
        return ylds, manual

    def _before_run(self):
        self._changes = ({}, {})
        self._run_season_name = self._season_name()          # read on the screen, used by the background job
        if self.table is None or self.manual is None:
            return None
        ylds, manual = self._typed()
        errors, changes = [], []
        for check, table, typed in ((yields.check, self.table, ylds), (annex_manual.check, self.manual, manual)):
            try:
                changes.append(check(table, typed))
            except ValueError as e:
                errors.append(str(e))
        if errors:
            msg = "\n\n".join(errors)
            self.status.configure(text=msg, style="StatusError.TLabel")
            show_error("Annexure values", ValueError(msg))
            return False
        self._changes = tuple(changes)
        return None

    def _job(self, state, year, season):
        ylds, manual = self._changes
        saved = yields.save(self.table, ylds, self.SOURCE) if ylds else 0
        saved += annex_manual.save(self.manual, manual) if manual else 0
        res = report.generate_annexures(state, year, season)
        res.saved = saved
        charts_file = paths.charts_file(state, year, self._run_season_name)
        if ylds and charts_file.exists():
            res.warnings.append(f"{charts_file.name} of this season was made before these yields — Generate "
                                f"Charts (7.4) again to use them.")
        return res

    def _after_run(self, res) -> None:
        self._load_values()                                   # the values as saved (re-read from the files)

    def _target(self, state, year, season_name):
        return paths.annexures_file(state, year, season_name)

    def _done_text(self, res):
        saved = f"{res.saved} value(s) saved in the CSV files. " if res.saved else ""
        return f"{saved}Saved {res.path.name} ({len(res.sheets)} sheets) in {res.path.parent}"


class ChartsPage(_SeasonPage):
    """7.4: Generate Charts only — no data entry here (owner, 2026-12-04, F53): the 5-year yields are filled in /
    corrected on 7.3 Annexures and read by the charts from the same All_Crops.csv files."""
    title = "Module 7.4 — Charts"
    subtitle = ("One line chart per crop: the 5-year trend of the yield rate under ICS (Pooled) and CES, from "
                "each year's All_Crops.csv (Module 6, or filled in on 7.3 Annexures); saved as Charts.xlsx.")
    tile = "Generate Charts"
    running = "Generating Charts…"

    def _target(self, state, year, season_name):
        return paths.charts_file(state, year, season_name)

    def _job(self, state, year, season):
        return charts.generate(state, year, season)

    def _done_text(self, res):
        names = ", ".join(t.name for t in res.trends)
        return f"Saved {res.path.name} ({len(res.trends)} chart(s): {names}) in {res.path.parent}"
