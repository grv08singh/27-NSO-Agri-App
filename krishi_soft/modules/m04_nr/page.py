"""Module 4 page: the Module 6.1 panel — Season radio buttons (+ All seasons; first season selected on arrival) and
Crop(s) tick boxes (Select All / Clear All; at least one) — + tile 'Generate NR' + Central / State NR lists +
open-folder button. Files are saved per crop (service.generate)."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.modules.m04_nr import service
from krishi_soft.ui.components import open_folder, show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.table import DataFrameTable
from krishi_soft.ui.selection_panel import MANY, SelectionPanel
from krishi_soft.ui.scaling import px

ALL_SEASONS, ALL = "All seasons", "ALL"


class NRPage(ModulePage):
    title = "Module 4 — Generate NR"
    subtitle = ("Lists of schedules planned in the Master List but not yet received (no Sch20RC7 row), "
                "for the selected season or all seasons.")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.folder = None
        self.season_labels: dict[str, str] = {}             # SEASONCODE (ALL = all seasons) -> label
        bar = ttk.Frame(self)
        bar.pack(anchor="w", fill="x")
        self.panel = SelectionPanel(bar, samples=None, crops=MANY, on_season=self._season_changed,
                                    on_change=self._clear_results)
        self.panel.pack(side="left", fill="y", padx=(0, 14))
        self.crop_grid = self.panel.crop_grid
        acts = ttk.Frame(bar)
        acts.pack(side="left", fill="y")
        tile_button(acts, "Generate NR", self._run).pack(anchor="w", fill="x")
        self.open_btn = ttk.Button(acts, text="Open NR folder", state="disabled",
                                   command=lambda: open_folder(self.folder))
        self.open_btn.pack(anchor="w", fill="x", pady=(8, 0))
        self.folder_label = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(1000))
        self.folder_label.pack(anchor="w", pady=(6, 0))                   # below the bar: a long path wraps
        panes = ttk.Panedwindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True, pady=10)
        left, right = ttk.Frame(panes), ttk.Frame(panes)
        panes.add(left, weight=1)
        panes.add(right, weight=1)
        self.central_lbl = ttk.Label(left, text="Central NR", style="Sub.TLabel")
        self.central_lbl.pack(anchor="w")
        self.central = DataFrameTable(left, height=8)
        self.central.pack(fill="both", expand=True)
        self.state_lbl = ttk.Label(right, text="State NR", style="Sub.TLabel")
        self.state_lbl.pack(anchor="w")
        self.state_tbl = DataFrameTable(right, height=8)
        self.state_tbl.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self) -> None:
        """Year/State changed: the seasons of this state (+ All seasons, last); the first season selected."""
        seasons = service.seasons(self.state, self.year) if self.state and self.year else []
        self.season_labels = {code: f"{code} · {name}" if name else code for code, name in seasons}
        if seasons:
            self.season_labels[ALL] = ALL_SEASONS
        self.panel.set_seasons(list(self.season_labels.items()))
        self.panel.select_first()
        self._clear_results()

    def _season(self) -> str | None:
        code = self.panel.season()
        return None if code in ("", ALL) else code

    def _season_changed(self) -> None:
        opts = service.crop_options(self.state, self.year, self._season()) if self.panel.season() else []
        self.panel.set_crops([(cd, f"{cd} - {nm}" if nm else cd) for cd, nm in opts])

    def _clear_results(self) -> None:
        self.central.clear()
        self.state_tbl.clear()
        self.central_lbl.configure(text="Central NR")
        self.state_lbl.configure(text="State NR")
        self.open_btn.configure(state="disabled")
        self.folder_label.configure(text="")

    def _run(self) -> None:
        state, year = self.state, self.year
        season, crops = self._season(), self.panel.crops()
        if not self.panel.season() or not crops:
            show_error("Generate NR", ValueError("Select a season and at least one crop (Select All for every crop)"))
            return
        label = self.season_labels.get(self.panel.season(), ALL_SEASONS) + "   ·   crops " + ", ".join(crops)

        def done(res, err):
            if err:
                show_error("Generate NR failed", err)
                return
            self.folder = res.folder
            self.central.set_df(res.central)
            self.state_tbl.set_df(res.state)
            self.central_lbl.configure(text=f"Central NR — {len(res.central)} schedules   —   {label}")
            self.state_lbl.configure(text=f"State NR — {len(res.state)} schedules   —   {label}")
            self.open_btn.configure(state="normal")
            saved = (f"{len(res.saved)} file(s) saved, one per crop and sample" if res.saved
                     else "Nothing saved: no NR rows")
            self.folder_label.configure(text=f"{res.folder}\n{saved}")
        self.app.run_task("Generating NR…", lambda _p: service.generate(state, year, season=season, crops=crops),
                          done)
