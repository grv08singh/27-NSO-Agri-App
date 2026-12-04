"""Module 2 page: tile 'Import Schedules' + run report; on arrival (and after an import) the schedules already
imported for the workspace's State + Year are shown (owner, 2026-12-04, F47)."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.core import paths
from krishi_soft.modules.m02_import_schedules import service
from krishi_soft.ui.components import ReportView, open_folder, show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.scaling import px
from krishi_soft.ui.table import DataFrameTable


class ImportSchedulesPage(ModulePage):
    title = "Module 2 — Import Schedules"
    subtitle = ("Imports every .mdb file in the Import_Schedules folder (all states and years it contains) into "
                "Sch20RC7.csv and the block-wise CSV files; imported files are then moved to its _Processed "
                "sub-folder so they are not imported again. Re-importing a schedule replaces its rows.")

    def __init__(self, master, app):
        super().__init__(master, app)
        bar = ttk.Frame(self)
        bar.pack(anchor="w", fill="x")
        tile_button(bar, "Import Schedules", self._run).pack(side="left")
        ttk.Button(bar, text="Open input folder",
                   command=lambda: self._open_input()).pack(side="left", padx=12)
        self.files_label = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(950))
        self.files_label.pack(anchor="w", fill="x", pady=(6, 0))         # own line: a long path wraps
        self.report = ReportView(self, "Schedules have errors")
        self.report.pack(fill="x", pady=(10, 0))
        self.imported_lbl = ttk.Label(self, style="Section.TLabel")
        self.imported_lbl.pack(anchor="w", pady=(10, 4))
        self.imported = DataFrameTable(self, height=8)
        self.imported.pack(fill="both", expand=True)
        self.refresh()

    def _open_input(self) -> None:
        open_folder(paths.import_schedules_dir(), create=True)          # made when it does not exist yet
        self.refresh()

    def on_show(self) -> None:
        self._load_imported()

    def refresh(self) -> None:
        n = len(service.input_files())
        self.files_label.configure(text=f"{n} file(s) waiting in {paths.import_schedules_dir()} (imported files "
                                        f"are moved to its {paths.processed_dir(paths.import_schedules_dir()).name} "
                                        "sub-folder)")
        self._load_imported()

    def _load_imported(self) -> None:
        """The schedules imported before for this State + Year (Sch20RC7.csv), newest import first."""
        state, year = self.state, self.year
        df = service.imported_schedules(state, year) if state and year else None
        if df is None or df.empty:
            self.imported.clear()
            self.imported_lbl.configure(text=f"No schedules imported yet for {state} {year}" if state else "")
            return
        when = service.last_import(df)
        self.imported_lbl.configure(text=f"Imported schedules — {state} {year}: {len(df):,} schedule(s)"
                                         + (f", last import {when}" if when else ""))
        self.imported.set_df(df)

    def _run(self) -> None:
        def done(rep, err):
            if err:
                show_error("Import Schedules failed", err)
                return
            self.report.show(rep)
            self.app.refresh_context()
            self.refresh()
        self.app.run_task("Importing schedules…", lambda progress: service.import_schedules(progress), done)
