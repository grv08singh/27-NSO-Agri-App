"""Module 2 page: tile 'Import Schedules' + run report."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.core import paths
from krishi_soft.modules.m02_import_schedules import service
from krishi_soft.ui.components import ReportView, open_folder, show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.scaling import px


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
        self.report.pack(fill="both", expand=True, pady=10)
        self.refresh()

    def _open_input(self) -> None:
        open_folder(paths.import_schedules_dir(), create=True)          # made when it does not exist yet
        self.refresh()

    def refresh(self) -> None:
        n = len(service.input_files())
        self.files_label.configure(text=f"{n} file(s) waiting in {paths.import_schedules_dir()} (imported files "
                                        f"are moved to its {paths.processed_dir(paths.import_schedules_dir()).name} "
                                        "sub-folder)")

    def _run(self) -> None:
        def done(rep, err):
            if err:
                show_error("Import Schedules failed", err)
                return
            self.report.show(rep)
            self.app.refresh_context()
        self.app.run_task("Importing schedules…", lambda progress: service.import_schedules(progress), done)
