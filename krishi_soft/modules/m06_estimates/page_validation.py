"""Module 6.1 page: Season (one), Sample (one), Crop(s) (one or more; Select All / Clear All) — ui/selection_panel,
first season and sample selected on arrival — + tile 'Validate Schedules' + result
banner + failed-schedule list, from which errors can be ignored (one, several or all rows) so those schedules are
added to the validated CSVs. Only the selected schedules are validated; the others keep their result."""
from __future__ import annotations

from tkinter import messagebox, ttk

from krishi_soft.core import paths
from krishi_soft.modules.m06_estimates import validation as service
from krishi_soft.ui.components import open_folder, show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.table import DataFrameTable
from krishi_soft.ui.selection_panel import MANY, ONE, SelectionPanel
from krishi_soft.ui.scaling import px

SAMPLE_NAMES = {"1": "Central", "2": "State"}


class ValidationPage(ModulePage):
    title = "Module 6.1 — Validate Schedules"
    subtitle = ("Checks the imported schedules of the selected season, sample and crop(s). "
                "Passed schedules are copied to the 'validated' folder; failures are listed below and saved as "
                "validation_failed.csv. Select rows to ignore their errors and add those schedules to the validated "
                "list. Schedules of other seasons, samples and crops keep their result.")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.folder = None
        self.sel = service.ALL
        self.opts = {"seasons": [], "samples": [], "crops": {}}
        bar = ttk.Frame(self)
        bar.pack(anchor="w", fill="x")
        self.panel = SelectionPanel(bar, samples=ONE, crops=MANY, on_season=self._season_changed,
                                    on_change=self._selection_edited)
        self.panel.pack(side="left", fill="y", padx=(0, 10))
        self.crop_grid = self.panel.crop_grid
        self._crops_for: tuple = ()                       # (season, sample) of the crop list shown
        acts = ttk.Frame(bar)
        acts.pack(side="left", fill="y")
        tile_button(acts, "Validate Schedules", self._run).pack(anchor="w", fill="x")
        self.open_btn = ttk.Button(acts, text="Open folder", state="disabled", command=lambda: open_folder(self.folder))
        self.open_btn.pack(anchor="w", fill="x", pady=(8, 0))
        self.summary = ttk.Label(self, style="OkBanner.TLabel")
        self.done_note = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(1000))
        self.done_note.pack(anchor="w", pady=(8, 0))
        self.warn = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(1000))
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

        self.table = DataFrameTable(self, height=7, multi=True, on_select=lambda _i: self._selection_changed())
        self.table.pack(fill="both", expand=True, pady=6)
        self.refresh()

    def refresh(self) -> None:
        """Year/State changed: seasons and samples of the Master List; the first season and sample selected."""
        self.opts = service.options(self.state, self.year)
        self.panel.set_seasons([(code, f"{code} · {name}" if name else code) for code, name in self.opts["seasons"]])
        self.panel.set_samples([(s, f"{SAMPLE_NAMES.get(s, s)} ({s})") for s in self.opts["samples"]])
        self.panel.select_first(sample=True)
        self._load_crops()
        self._selection_edited()

    def _season_changed(self) -> None:
        self._load_crops()

    def _load_crops(self, keep_ticks: bool = False) -> None:
        """The season's crops, without those validated already for this sample whose schedules have not changed
        since (F47; they come back when an input file changes)."""
        season, sample = self.panel.season(), self.panel.sample()
        ticks = set(self.panel.crops()) if keep_ticks else set()
        crops = self.opts["crops"].get(season, [])
        try:
            done = service.validated_crops(self.state, self.year, season, sample)
        except (OSError, ValueError):
            done = set()
        shown = [(cd, f"{cd} - {nm}" if nm else cd) for cd, nm in crops if cd not in done]
        self.panel.set_crops(shown)
        self.panel.select_crops([cd for cd, _t in shown if cd in ticks])
        self._crops_for = (season, sample)
        names = [f"{cd} - {nm}" if nm else cd for cd, nm in crops if cd in done]
        self.done_note.configure(text=(f"Already validated, schedules unchanged since (not shown): {', '.join(names)}"
                                       if names else ""))

    def _selection(self) -> service.Selection:
        return service.Selection(self.panel.season() or None, self.panel.sample() or None,
                                 tuple(self.panel.crops()))

    def _selection_edited(self) -> None:
        """A new choice: the list shown belongs to the previous selection."""
        if (self.panel.season(), self.panel.sample()) != self._crops_for:    # another sample: other crops are done
            self._load_crops(keep_ticks=True)
        self._clear_result()

    def _clear_result(self) -> None:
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
        state, year, sel = self.state, self.year, self._selection()
        if not sel.season or not sel.sample or not sel.crops:
            show_error("Validate Schedules", ValueError("Select a season, a sample and at least one crop "
                                                        "(Select All for every crop)"))
            return

        def done(res, err):
            if err:
                show_error("Validation failed", err)
                return
            self.sel = sel
            self._show(res)
            self._load_crops(keep_ticks=True)            # crops that all passed leave the list (F47)
        self.app.run_task("Validating schedules…", lambda _p: service.validate(state, year, sel), done)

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
            self._load_crops(keep_ticks=True)
        sel = self.sel
        self.app.run_task("Ignoring errors and re-validating…",
                          lambda _p: service.ignore_errors(state, year, uids, sel), done)
