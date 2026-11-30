"""Module 8 page: Season radio buttons (the Module 6 panel; first season selected on arrival) + tile 'Generate RC7'
+ Open folder; below, tabs: Crop summary (NEXP, received, NEXNR, CONFAC and the estimate used, per sample and crop)
and the cleaned RC7 of each sample; both samples are saved in one <Season Nm>_RC7.csv."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.core import paths
from krishi_soft.modules.m08_rc7 import service
from krishi_soft.ui.components import open_folder, show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.scaling import px
from krishi_soft.ui.selection_panel import SelectionPanel
from krishi_soft.ui.table import DataFrameTable


class RC7Page(ModulePage):
    title = "Module 8 — RC7 Preparation"
    subtitle = ("Sch20RC7 of the selected season with NEXP (planned in the Master List), NEXNR (planned − received) "
                "and CONFAC (10000 × driage or ginning ratio × conversion factor × recovery ratio of the crop's "
                "estimate), cleaned with the RC7 cleaning rules; saved in one file per season.")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.result: service.RC7Result | None = None
        bar = ttk.Frame(self)
        bar.pack(anchor="w", fill="x")
        self.panel = SelectionPanel(bar, samples=None, crops=None, on_change=self._clear)
        self.panel.pack(side="left", fill="y", padx=(0, 14))
        tile_button(bar, "Generate RC7", self._run).pack(side="left")
        self.open_btn = ttk.Button(bar, text="Open folder", state="disabled",
                                   command=lambda: open_folder(paths.rc7_dir(self.state, self.year)))
        self.open_btn.pack(side="left", padx=12)
        self.status = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(1100))
        self.status.pack(anchor="w", fill="x", pady=(6, 0))
        self.book = ttk.Notebook(self)
        self.book.pack(fill="both", expand=True, pady=(10, 0))
        self.refresh()

    # ---------------------------------------------------------------- context
    def refresh(self) -> None:
        seasons = service.seasons(self.state, self.year) if self.state and self.year else []
        self.panel.set_seasons([(code, f"{code} · {name}" if name else code) for code, name in seasons])
        self.panel.select_first()
        self._clear()

    def _clear(self) -> None:
        self.result = None
        for tab in self.book.tabs():
            self.book.forget(tab)
        self.status.configure(text="Select a season, then Generate RC7.", style="Sub.TLabel")

    def _tab(self, title: str, df, fit: bool = False) -> None:
        frame = ttk.Frame(self.book, padding=8, width=px(700), height=px(300))
        frame.pack_propagate(False)              # the 61-column RC7 scrolls inside its tab, not the whole page
        self.book.add(frame, text=f"  {title}  ")
        t = DataFrameTable(frame, height=14, fit=fit)
        t.pack(fill="both", expand=True)
        t.set_df(df)

    # ---------------------------------------------------------------- Generate RC7
    def _run(self) -> None:
        season = self.panel.season()
        if not season:
            show_error("RC7 Preparation", ValueError("No season found in the Master List of this state"))
            return
        state, year = self.state, self.year

        def done(res, err):
            if err:
                show_error("RC7 Preparation failed", err)
                return
            self._clear()
            self.result = res
            self._tab("Crop summary", res.summary, fit=True)
            for name, df in res.tables.items():
                self._tab(f"{name} RC7 ({len(df)})", df)
            self.open_btn.configure(state="normal")
            rows = " + ".join(f"{len(df)} {name}" for name, df in res.tables.items())
            text = f"Season {res.season} · {res.season_name}: saved {res.saved.name} ({rows} rows)"
            self.status.configure(text=text + ("\n" + "\n".join(res.warnings) if res.warnings else ""),
                                  style="StatusError.TLabel" if res.warnings else "StatusOk.TLabel")
        self.app.run_task("Generating RC7…", lambda _p: service.generate(state, year, season), done)
