"""6.5 Confidential Sheet page: Season / Crop + 'Generate Confidential Sheet' (enabled only when 6.4 is done), then
the sheet exactly as conf('P) (confidential.layout drawn by FormSheet) with two editable remark lines; Save writes
the remarks and the sheet again; then Save Estimate PDF prints every sheet of the crop workbook into one PDF."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.modules.m06_estimates import confidential, done
from krishi_soft.modules.m06_estimates.page_common import GROUP, Picker, get_ctx, open_estimates_folder
from krishi_soft.ui.components import show_error, tile_button
from krishi_soft.ui.form_grid import FormSheet, ScrollFrame
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.scaling import px


class ConfidentialPage(ModulePage):
    title = "Module 6.5 — Confidential Sheet"
    subtitle = ("Not for Cotton (cotton runs as a whole from 6.2).  "
                "Sheet conf('P) of the T-test workbook: current, previous-year and GCES yield with % S.E., % differences "
                "(* = significant in 6.4), planned, analysed and response — the first sheet of the crop workbook.")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.res: confidential.ConfidentialResult | None = None
        self._saved_values: dict | None = None
        top = ttk.Frame(self)
        top.pack(fill="x")
        self.picker = Picker(top, GROUP, with_samples=False, on_change=self._clear,
                             done_fn=lambda s, n, _sa, crops: done.confidential_done(self.state, self.year, s, n, crops))
        self.picker.pack(side="left", fill="y")
        acts = ttk.Frame(top)
        acts.pack(side="left", fill="y", padx=(16, 0))
        self.gen_btn = tile_button(acts, "Generate Confidential Sheet", self._generate, small=True)
        self.gen_btn.pack(anchor="w")
        self.open_btn = ttk.Button(acts, text="Open estimates folder",          # always enabled (F47)
                                   command=lambda: open_estimates_folder(self.state, self.year, self.picker.season()[1]))
        self.open_btn.pack(anchor="w", pady=(10, 0))
        self.status = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(1100))
        self.status.pack(anchor="w", fill="x", pady=(8, 0))             # below the selection panel

        bottom = ttk.Frame(self)
        bottom.pack(side="bottom", fill="x", pady=(6, 0))
        self.save_btn = ttk.Button(bottom, text="Save Confidential Sheet", style="Home.TButton", state="disabled",
                                   command=self._save)
        self.save_btn.pack(side="left")
        self.pdf_btn = ttk.Button(bottom, text="Save Estimate PDF", style="Home.TButton", state="disabled",
                                  command=self._save_pdf)
        self.pdf_btn.pack(side="left", padx=(12, 0))
        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True, pady=(12, 0))
        self.sheet = FormSheet(self.scroll.inner, on_edit=self._edited)
        self.sheet.pack(anchor="nw")
        self.refresh()

    def refresh(self) -> None:
        self.picker.reload(self.state, self.year)
        self._clear()

    def on_show(self) -> None:
        ctx = get_ctx(self.app)
        if ctx.get("crop_cd"):
            self.picker.apply(ctx)
        self._clear()

    def _clear(self) -> None:
        self.res = None
        self.sheet.build_form(None)
        self.save_btn.configure(state="disabled")
        self.pdf_btn.configure(state="disabled")
        self._saved_values = None
        self._update_button()

    def _update_button(self) -> None:
        (season, season_name), crop_cd = self.picker.season(), self.picker.crop_cd()
        ok = bool(season and crop_cd) and confidential.ready(self.state, self.year, season, season_name, crop_cd)
        is_done = bool(self.picker.locked_selected())
        self.gen_btn.configure(state="normal" if ok and not is_done else "disabled")
        if not crop_cd:
            msg = "Select a season and crop."
        elif is_done:
            msg = "Confidential Sheet already made for this crop; the 6.4 T-test has not changed since."
        elif ok:
            msg = "T-test results found — click Generate Confidential Sheet."
        else:
            msg = "Complete 6.4 T-test for this crop first."
        self.status.configure(text=msg, style="Sub.TLabel" if ok or not crop_cd else "Error.TLabel")

    def _generate(self) -> None:
        (season, season_name), crop_cd = self.picker.season(), self.picker.crop_cd()
        state, year = self.state, self.year

        def done(res, err):
            if err:
                show_error("Confidential Sheet", err)
                return
            self.res = res
            self.sheet.build_form(confidential.layout(res))
            self.scroll.top()
            self.open_btn.configure(state="normal")
            self.save_btn.configure(state="normal")
            self.pdf_btn.configure(state="disabled")                  # after Save Confidential Sheet
            self._saved_values = None
            self._saved(res)
            self.picker.update_done()                    # the crop is done now (locked; F47)
        self.app.run_task("Generating Confidential Sheet…",
                          lambda _p: confidential.generate(state, year, season, season_name, crop_cd), done)

    def _save(self) -> None:
        res, values = self.res, self.sheet.values()

        def done(_path, err):
            if err:
                show_error("Save Confidential Sheet", err)
                return
            self._saved(res)
            self._saved_values = values
            self.pdf_btn.configure(state="normal")
        self.app.run_task("Saving…", lambda _p: confidential.save(res, values), done)

    def _edited(self, _key: str) -> None:
        """A remark changed after saving: save the sheet again before the PDF (back to the saved text: enabled)."""
        same = self._saved_values is not None and self.sheet.values() == self._saved_values
        self.pdf_btn.configure(state="normal" if same else "disabled")

    def _save_pdf(self) -> None:
        """Every sheet of the crop workbook, first to last, into <Crop_cd>_<Season Name>_<Crop_Nm>.pdf."""
        res = self.res

        def done(path, err):
            if err:
                show_error("Save Estimate PDF", err)
                return
            self.status.configure(style="Ok.TLabel", text=f"Saved {path.name} — all sheets of {res.workbook.name}, "
                                                          "first to last.")
        self.app.run_task("Saving the estimate PDF (Excel)…", lambda _p: confidential.save_pdf(res), done)

    def _saved(self, res) -> None:
        self.status.configure(style="Error.TLabel" if res.warnings else "Ok.TLabel", text=(
            f"Saved '{confidential.SHEET}' (first sheet) in {res.workbook.name}; remarks in All_Crops.csv."
            + ("\n" + "\n".join(res.warnings) if res.warnings else "")))
