"""Module 4 page: Season dropdown + tile 'Generate NR' + Central / State NR lists + open-folder button."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.modules.m04_nr import service
from krishi_soft.ui.components import card, open_folder, show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.table import DataFrameTable

ALL_SEASONS = "All seasons"


class NRPage(ModulePage):
    title = "Module 4 — Generate NR"
    subtitle = ("Lists of schedules planned in the Master List but not yet received (no Sch20RC7 row), "
                "for the selected season or all seasons.")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.folder = None
        self.season_codes: dict[str, str | None] = {}      # dropdown label -> SEASONCODE (None = all)
        bar = ttk.Frame(self)
        bar.pack(anchor="w", fill="x")
        pick = card(bar, padding=12)
        pick.pack(side="left", fill="y", padx=(0, 14))
        ttk.Label(pick, text="Season", style="CardTitle.TLabel").pack(anchor="w")
        self.season_box = ttk.Combobox(pick, state="readonly", width=20, font=("Segoe UI", 11))
        self.season_box.pack(anchor="w", pady=(6, 0))
        self.season_box.bind("<<ComboboxSelected>>", lambda _e: self._clear_results())
        tile_button(bar, "Generate NR", self._run).pack(side="left")
        self.open_btn = ttk.Button(bar, text="Open NR folder", state="disabled",
                                   command=lambda: open_folder(self.folder))
        self.open_btn.pack(side="left", padx=12)
        self.folder_label = ttk.Label(bar, style="Sub.TLabel")
        self.folder_label.pack(side="left")
        panes = ttk.Panedwindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True, pady=10)
        left, right = ttk.Frame(panes), ttk.Frame(panes)
        panes.add(left, weight=1)
        panes.add(right, weight=1)
        self.central_lbl = ttk.Label(left, text="Central NR", style="Sub.TLabel")
        self.central_lbl.pack(anchor="w")
        self.central = DataFrameTable(left, height=20)
        self.central.pack(fill="both", expand=True)
        self.state_lbl = ttk.Label(right, text="State NR", style="Sub.TLabel")
        self.state_lbl.pack(anchor="w")
        self.state_tbl = DataFrameTable(right, height=20)
        self.state_tbl.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self) -> None:
        """Year/State changed: reload the seasons of this state and clear the lists."""
        seasons = service.seasons(self.state, self.year) if self.state and self.year else []
        self.season_codes = {ALL_SEASONS: None}
        self.season_codes.update({f"{code} · {name}" if name else code: code for code, name in seasons})
        labels = list(self.season_codes)
        self.season_box.configure(values=labels, state="readonly" if seasons else "disabled")
        self.season_box.set(labels[1] if len(labels) == 2 else ALL_SEASONS)   # only one season: pick it
        self._clear_results()

    def _clear_results(self) -> None:
        self.central.clear()
        self.state_tbl.clear()
        self.central_lbl.configure(text="Central NR")
        self.state_lbl.configure(text="State NR")
        self.open_btn.configure(state="disabled")
        self.folder_label.configure(text="")

    def _run(self) -> None:
        state, year = self.state, self.year
        label = self.season_box.get() or ALL_SEASONS
        season = self.season_codes.get(label)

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
            self.folder_label.configure(text=str(res.folder))
        self.app.run_task("Generating NR…", lambda _p: service.generate(state, year, season=season), done)
