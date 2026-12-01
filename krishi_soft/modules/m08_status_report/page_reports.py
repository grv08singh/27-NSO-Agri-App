"""Pages of 8.2 Tables, 8.3 Annexures and 8.4 Charts: the Season panel of Module 6 (first season selected on
arrival) + one Generate tile + Open file + Open folder, and a status line. The workbooks are not shown on the
screen (owner): the status says which file is saved, when, and the warnings of the last run.

On arrival and whenever a season is chosen, a workbook saved before for that season is found and offered
(Open file) without generating it again; the Generate tile always builds it again from the latest data."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from tkinter import ttk

from krishi_soft.core import paths
from krishi_soft.modules.m08_status_report import charts, rc7, report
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
        self.app.run_task(self.running, lambda _p: self._job(state, year, season), done)


class TablesPage(_SeasonPage):
    title = "Module 8.2 — Tables"
    subtitle = ("RC7-Y1 … RC7-Y13, Tab 8 / 9 / 10 and Table Y-8(I) / Y-9(I) / Y-10(I) of the season, calculated "
                "from 8.1's RC7.csv (this year and the previous one) exactly as the NSO report workbooks do, in "
                "their layout; saved as Tables.xlsx.")
    tile = "Generate Tables"
    running = "Generating Tables…"

    def _target(self, state, year, season_name):
        return paths.tables_file(state, year, season_name)

    def _job(self, state, year, season):
        return report.generate_tables(state, year, season)

    def _done_text(self, res):
        return f"Saved {res.path.name} ({len(res.sheets)} sheets) in {res.path.parent}"


class AnnexuresPage(TablesPage):
    title = "Module 8.3 — Annexures"
    subtitle = ("Annex-XIX … Annex-XXIV (bilingual) calculated from 8.1's RC7.csv of this and the previous year as "
                "the NSO annexure workbooks do, + Annex-XXV: ICS (Central / State / Pooled) and CES yield and %SE of "
                "the last five years from Module 7; saved as Annexures.xlsx.")
    tile = "Generate Annexures"
    running = "Generating Annexures…"

    def _target(self, state, year, season_name):
        return paths.annexures_file(state, year, season_name)

    def _job(self, state, year, season):
        return report.generate_annexures(state, year, season)


class ChartsPage(_SeasonPage):
    title = "Module 8.4 — Charts"
    subtitle = ("One line chart per crop: the 5-year trend of the yield rate under ICS (Pooled) and CES, from "
                "Annex-XXV of 8.3's Annexures.xlsx; saved as Charts.xlsx.")
    tile = "Generate Charts"
    running = "Generating Charts…"

    def _target(self, state, year, season_name):
        return paths.charts_file(state, year, season_name)

    def _job(self, state, year, season):
        return charts.generate(state, year, season)

    def _done_text(self, res):
        names = ", ".join(t.name for t in res.trends)
        return f"Saved {res.path.name} ({len(res.trends)} chart(s): {names}) in {res.path.parent}"
