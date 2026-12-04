"""6.4 T-test page: Season / Crop + Submit; tabs T-test Central, T-test State, T-test Pooled, each drawn as its
sheet of the T-test workbooks (comb('c), comb('S), pool(p); ttest_sheets.py)."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.modules.m06_estimates import done, ttest
from krishi_soft.modules.m06_estimates.page_common import (GROUP, Picker, get_ctx, open_estimates_folder, refuse_done,
                                                           set_ctx)
from krishi_soft.ui.components import show_error, tile_button
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.form_grid import FormSheet, ScrollFrame
from krishi_soft.ui.scaling import px

TABS = ["Central", "State", "Pooled"]


class TTestPage(ModulePage):
    title = "Module 6.4 — T-test"
    subtitle = ("Not for Cotton (cotton runs as a whole from 6.2).  "
                "Combines the 6.2 estimates of the crop's varieties (single- or double-fold), pools Central and State, "
                "and tests current vs previous year, vs CES and Central vs State (|t| > 1.96 = significant).")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.res: ttest.TTestResult | None = None
        top = ttk.Frame(self)
        top.pack(fill="x")
        self.picker = Picker(top, GROUP, with_samples=False, on_change=self._clear,
                             done_fn=lambda s, n, _sa, crops: done.ttest_done(self.state, self.year, s, n, crops))
        self.picker.pack(side="left", fill="y")
        acts = ttk.Frame(top)
        acts.pack(side="left", fill="y", padx=(16, 0))
        tile_button(acts, "Submit", self._submit, small=True).pack(anchor="w")
        self.open_btn = ttk.Button(acts, text="Open estimates folder",          # always enabled (F47)
                                   command=lambda: open_estimates_folder(self.state, self.year, self.picker.season()[1]))
        self.open_btn.pack(anchor="w", pady=(10, 0))
        self.status = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(1100))
        self.status.pack(anchor="w", fill="x", pady=(8, 0))             # below the selection panel

        self.book = ttk.Notebook(self)
        self.book.pack(fill="both", expand=True, pady=(12, 0))
        self.sheets: dict[str, FormSheet] = {}
        self.empty: dict[str, ttk.Label] = {}
        for name in TABS:
            scroll = ScrollFrame(self.book, padding=6)
            self.book.add(scroll, text=f"  T-test {name}  ")
            self.empty[name] = ttk.Label(scroll.inner, style="Sub.TLabel")
            self.empty[name].pack(anchor="nw", padx=8, pady=8)
            self.sheets[name] = FormSheet(scroll.inner)
            self.sheets[name].pack(anchor="nw")

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", pady=(8, 0))
        self.next_btn = ttk.Button(bottom, text="Confidential Sheet  ⟶", style="Home.TButton", state="disabled",
                                   command=self._to_confidential)
        self.next_btn.pack(side="right")
        self.refresh()

    def refresh(self) -> None:
        self.picker.reload(self.state, self.year)
        self._clear()

    def on_show(self) -> None:
        ctx = get_ctx(self.app)
        if ctx.get("crop_cd") and (not self.res or self.res.crop_cd != ctx["crop_cd"]):
            self.picker.apply(ctx)
            self._clear()

    def _clear(self) -> None:
        self.res = None
        for name in TABS:
            self.sheets[name].build_form(None)
            self.empty[name].configure(text="")
        self.next_btn.configure(state="disabled")
        self.status.configure(text="Select a season and crop, then Submit.", style="Sub.TLabel")

    def _submit(self) -> None:
        (season, season_name), crop_cd = self.picker.season(), self.picker.crop_cd()
        if not crop_cd:
            show_error("T-test", ValueError("Select a crop"))
            return
        if refuse_done(self.picker, self.status, "The T-test is"):
            return
        state, year = self.state, self.year

        def done(res, err):
            if err:
                show_error("T-test", err)
                return
            self._clear()
            self.res = res
            for name in TABS:
                if name in res.estimates:
                    self.sheets[name].build_form(ttest.sheet_form(res, name))
                else:
                    self.empty[name].configure(text=f"No {name} T-test — see the message above.")
            self.open_btn.configure(state="normal")
            done_ = ", ".join(f"{k} ({e.fold})" for k, e in res.estimates.items())
            saved = f"Saved the T-test sheets in {res.workbook.name} and the estimates in All_Crops.csv." if res.workbook else ""
            self.status.configure(style="Error.TLabel" if res.warnings else "Ok.TLabel", text=(
                f"{res.crop_cd} {res.crop_nm} — {done_ or 'nothing to test'}. {saved}"
                + ("\n" + "\n".join(res.warnings) if res.warnings else "")))
            self.next_btn.configure(state="normal" if res.estimates else "disabled")
            first = next((i for i, n in enumerate(TABS) if n in res.estimates), 0)
            self.book.select(first)
            self.picker.update_done()                    # the crop is done now (locked; F47)
        self.app.run_task("Running T-test…", lambda _p: ttest.run(state, year, season, season_name, crop_cd), done)

    def _to_confidential(self) -> None:
        set_ctx(self.app, season=self.res.season, season_name=self.res.season_name, crop_cd=self.res.crop_cd)
        self.app.workspace.show_module("6.5")
