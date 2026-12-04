"""6.3 Information Accompanying page: Season / Sample(s) / Crop + Submit, then the form exactly as its print
test-data/04_estimate/IA.pdf (info.layout drawn by FormSheet); the green boxes are always editable;
percentages, totals and the ID follow as you type, a year typed in the 5-year table fetches its ICS / CES."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.modules.m06_estimates import done, info
from krishi_soft.modules.m06_estimates.page_common import (GROUP, Picker, open_estimates_folder, refuse_done, set_ctx,
                                                           warn_not_validated)
from krishi_soft.ui.components import show_error, tile_button
from krishi_soft.ui.form_grid import FormSheet, ScrollFrame
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.scaling import px

class InformationPage(ModulePage):
    title = "Module 6.3 — Information Accompanying"
    subtitle = ("Not for Cotton (cotton runs as a whole from 6.2).  "
                "The Information Accompanying form of ESTIMATE.accdb (as IA.pdf): current year calculated; the green "
                "boxes are filled from the saved files and can always be edited.")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.ia: info.IAData | None = None
        self._years: dict[str, str] = {}
        self._baseline: dict[str, str] = {}
        self._saved_ok = False
        top = ttk.Frame(self)
        top.pack(fill="x")
        self.picker = Picker(top, GROUP, with_samples=True, on_change=self._clear,
                             done_fn=lambda s, n, sa, crops: done.ia_done(self.state, self.year, s, n, sa, crops))
        self.picker.pack(side="left", fill="y")
        acts = ttk.Frame(top)
        acts.pack(side="left", fill="y", padx=(14, 0))
        tile_button(acts, "Submit", self._submit, small=True).pack(anchor="w", fill="x")
        self.open_btn = ttk.Button(acts, text="Open estimates folder", command=self._open_folder)   # always (F47)
        self.open_btn.pack(anchor="w", pady=(6, 0), fill="x")
        self.status = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(1100))
        self.status.pack(anchor="w", fill="x", pady=(8, 0))             # below the selection panel

        bottom = ttk.Frame(self)
        bottom.pack(side="bottom", fill="x", pady=(6, 0))
        self.save_btn = ttk.Button(bottom, text="Save Information Accompanying", style="Home.TButton",
                                   state="disabled", command=self._save)
        self.save_btn.pack(side="left")
        self.next_btn = ttk.Button(bottom, text="T-test  ⟶", style="Home.TButton", state="disabled",
                                   command=self._to_ttest)
        self.next_btn.pack(side="right")

        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True, pady=(10, 0))
        self.form = FormSheet(self.scroll.inner, on_edit=self._typed, on_commit=self._committed)
        self.form.pack(anchor="nw")
        self.refresh()

    # ---------------------------------------------------------------- context
    def refresh(self) -> None:
        self.picker.reload(self.state, self.year)
        self._clear()

    def _clear(self) -> None:
        self.ia = None
        self.form.build_form(None)
        self.form.pack_forget()
        self.save_btn.configure(state="disabled")
        self.next_btn.configure(state="disabled")
        self.status.configure(text="Select a season, sample(s) and crop, then Submit.", style="Sub.TLabel")

    def _open_folder(self) -> None:
        open_estimates_folder(self.state, self.year, self.picker.season()[1])

    # ---------------------------------------------------------------- Submit
    def _submit(self) -> None:
        (season, season_name), crop_cd, samples = self.picker.season(), self.picker.crop_cd(), self.picker.samples()
        if not season or not samples or not crop_cd:
            show_error("Information Accompanying", ValueError("Select a season, at least one sample and a crop"))
            return
        if refuse_done(self.picker, self.status, "The IA sheet is"):
            return
        state, year = self.state, self.year

        def done(ia, err):
            if err:
                if not warn_not_validated(err, self.status):
                    show_error("Information Accompanying", err)
                return
            self._clear()
            self.ia = ia
            self.form.build_form(info.layout(ia))
            self._years = {ye: r["YEAR"] for (ye, _i, _c), r in zip(info.FIVE, ia.five)}
            self.form.pack(anchor="nw")
            self.scroll.top()
            self.save_btn.configure(state="normal")
            self.open_btn.configure(state="normal")
            self._baseline, self._saved_ok = self.form.values(), ia.saved     # saved earlier: T-test ready
            self._next_state()
            self.status.configure(style="StatusError.TLabel" if ia.warnings else "StatusOk.TLabel", text=(
                f"{ia.crop_cd} {ia.crop_nm} ({', '.join(ia.crops)}) · {ia.sample_label} · current {ia.year}, "
                f"previous {ia.previous_year}" + ("\n" + "\n".join(ia.warnings) if ia.warnings else "")))
        self.app.run_task("Loading Information Accompanying…",
                          lambda _p: info.load(state, year, season, season_name, crop_cd, samples), done)

    def _values(self) -> dict[str, str]:
        return self.form.values()

    def _typed(self, _key: str) -> None:
        """Recalculate the previous-year percentages, cum. %, totals and the ID as in the Access form."""
        if not self.ia:
            return
        for key, text in info.computed(info.layout(self.ia, self._values())).items():
            self.form.set(key, text)
        self._next_state()

    def _next_state(self) -> None:
        """T-test is enabled when the data on screen is the data saved (loaded saved, or just saved); any edit
        disables it until Save."""
        same = self.form.values() == self._baseline
        self.next_btn.configure(state="normal" if self._saved_ok and same else "disabled")

    def _committed(self, key: str) -> None:
        """A year typed in DETAILS ON YIELD RATE: fetch its ICS and CES (when that year has them)."""
        if not self.ia or not (key.startswith("YE") and key[2:].isdigit()):
            return
        year = self.form.get(key)
        if self._years.get(key) == year:
            return
        self._years[key] = year
        ics, ces = info.refetch_year(self.ia, year)
        self.form.set(f"IY{key[2:]}", ics)
        self.form.set(f"CY{key[2:]}", ces)
        self._next_state()

    # ---------------------------------------------------------------- Save
    def _save(self) -> None:
        ia, values = self.ia, self._values()

        def done(path, err):
            if err:
                show_error("Save Information Accompanying", err)
                return
            self.status.configure(style="StatusOk.TLabel", text=f"Saved sheet '{info.IA_SHEET}' in {path.name} and the "
                                                                f"row {ia.id} in All_Crops.csv (previous-year values and "
                                                                f"CES in the All_Crops.csv of their years).")
            self._baseline, self._saved_ok = values, True
            self._next_state()
            self.picker.update_done()                    # the crop is done now (locked; F47)
        self.app.run_task("Saving…", lambda _p: info.save(ia, values), done)

    def _to_ttest(self) -> None:
        set_ctx(self.app, season=self.ia.season, season_name=self.ia.season_name, crop_cd=self.ia.crop_cd,
                samples=list(self.ia.samples))
        self.app.workspace.show_module("6.4")
