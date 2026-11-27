"""Module 6 page: tile 'Validate Schedules' + result banner + failed-schedule list, from which errors can be
ignored (one, several or all rows) so those schedules are added to the validated CSVs."""
from __future__ import annotations

from tkinter import messagebox, ttk

from krishi_soft.core import paths
from krishi_soft.modules.m06_validation import service
from krishi_soft.ui.components import open_folder, show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.table import DataFrameTable


class ValidationPage(ModulePage):
    title = "Module 6 — Validate Schedules"
    subtitle = ("Checks every imported schedule. Passed schedules are copied to the 'validated' folder; "
                "failures are listed below and saved as validation_failed.csv. Select rows to ignore their "
                "errors and add those schedules to the validated list.")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.folder = None
        bar = ttk.Frame(self)
        bar.pack(anchor="w", fill="x")
        tile_button(bar, "Validate Schedules", self._run).pack(side="left")
        self.open_btn = ttk.Button(bar, text="Open folder", state="disabled", command=lambda: open_folder(self.folder))
        self.open_btn.pack(side="left", padx=12)
        self.summary = ttk.Label(self, style="OkBanner.TLabel")
        self.warn = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=1000)
        self.warn.pack(anchor="w", pady=(10, 0))

        self.actions = ttk.Frame(self)
        self.select_all_btn = ttk.Button(self.actions, text="Select all", command=self._select_all)
        self.select_all_btn.pack(side="left")
        ttk.Button(self.actions, text="Clear selection",
                   command=lambda: self.table.tree.selection_remove(self.table.tree.selection())).pack(
            side="left", padx=(8, 0))
        self.ignore_btn = ttk.Button(self.actions, text="Ignore errors  ⟶  add to validated", style="Home.TButton",
                                     state="disabled", command=self._ignore)
        self.ignore_btn.pack(side="left", padx=(16, 0))
        self.sel_label = ttk.Label(self.actions, style="Sub.TLabel")
        self.sel_label.pack(side="left", padx=12)

        self.table = DataFrameTable(self, height=16, multi=True, on_select=lambda _i: self._selection_changed())
        self.table.pack(fill="both", expand=True, pady=6)

    def refresh(self) -> None:
        self.summary.pack_forget()
        self.actions.pack_forget()
        self.warn.configure(text="")
        self.table.clear()
        self.open_btn.configure(state="disabled")

    # ---------------------------------------------------------------- show a result
    def _show(self, res: service.ValidationResult) -> None:
        n_failed = res.checked - res.passed
        ignored = f" ({res.ignored} with ignored errors)" if res.ignored else ""
        self.summary.configure(
            text=f"{res.checked} schedules checked: {res.passed} passed{ignored}, {n_failed} failed "
                 f"({len(res.failed)} errors)", style="ErrorBanner.TLabel" if n_failed else "OkBanner.TLabel")
        self.summary.pack(fill="x", pady=(14, 0), before=self.warn)
        w = res.warnings
        self.warn.configure(text="\n".join(w[:3] + ([f"… and {len(w) - 3} more warnings"] if len(w) > 3 else [])))
        if n_failed:
            self.actions.pack(fill="x", pady=(10, 0), before=self.table)
        else:
            self.actions.pack_forget()
        self.table.set_df(res.failed, hidden=["UID"])
        self.folder = res.folder
        self.open_btn.configure(state="normal")
        self._selection_changed()

    def _selected_uids(self) -> list[str]:
        df = self.table.df
        return sorted(set(df.iloc[self.table.selected_indices()]["UID"])) if not df.empty else []

    def _selection_changed(self) -> None:
        rows = len(self.table.selected_indices())
        uids = self._selected_uids() if rows else []
        self.sel_label.configure(text=f"{rows} row(s) selected — {len(uids)} schedule(s)" if rows else
                                 "Select rows (Ctrl / Shift + click) or use Select all")
        self.ignore_btn.configure(state="normal" if rows else "disabled")

    def _select_all(self) -> None:
        self.table.select_all()
        self._selection_changed()

    # ---------------------------------------------------------------- actions
    def _run(self) -> None:
        state, year = self.state, self.year

        def done(res, err):
            if err:
                show_error("Validation failed", err)
                return
            self._show(res)
        self.app.run_task("Validating schedules…", lambda _p: service.validate(state, year), done)

    def _ignore(self) -> None:
        uids = self._selected_uids()
        if not uids:
            return
        n_rows = int(self.table.df["UID"].isin(set(uids)).sum())
        ok = messagebox.askyesno(
            "Ignore errors",
            f"Ignore all {n_rows} current error(s) of {len(uids)} schedule(s) and add them to the validated "
            f"schedules?\n\nThe ignored errors are recorded in "
            f"{paths.ignored_errors_file(self.state, self.year).name}. If a schedule later shows a different "
            "error, it will fail again.")
        if not ok:
            return
        state, year = self.state, self.year

        def done(res, err):
            if err:
                show_error("Ignore errors failed", err)
                return
            self._show(res)
        self.app.run_task("Ignoring errors and re-validating…", lambda _p: service.ignore_errors(state, year, uids),
                          done)
