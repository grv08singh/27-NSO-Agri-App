"""7.1 for cotton: the tabs BD-Cotton_A, BD-Cotton_B, Prev_year_details, Calculations, Information Accompanying,
T-test, Confidential — each drawn from its saved sheet (cotton_book.forms), each with NEXT. Prev_year_details NEXT
saves the typed previous-year values to the files of those years and recalculates; the dates (Information
Accompanying) and the remarks (Confidential) are saved with their NEXT / Save."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.modules.m07_estimates import cotton, cotton_book as cb
from krishi_soft.ui.components import show_error
from krishi_soft.ui.form_grid import FormSheet, ScrollFrame

EDITABLE = {cb.PREV, cb.IA, cb.CONF}


class CottonView(ttk.Frame):
    def __init__(self, master, page):
        super().__init__(master)
        self.page = page
        self.run: cotton.CottonRun | None = None
        self.book = ttk.Notebook(self)
        self.book.pack(fill="both", expand=True)
        self.frames, self.sheets, self.scrolls = {}, {}, {}
        nxt = {cb.BD_A: ("NEXT  ⟶  BD-Cotton_B", lambda: self.goto(cb.BD_B)),
               cb.BD_B: ("NEXT  ⟶  Prev_year_details", lambda: self.goto(cb.PREV)),
               cb.PREV: ("NEXT  ⟶  save previous-year details and calculate", self._prev_next),
               cb.CALC: ("NEXT  ⟶  Information Accompanying", lambda: self.goto(cb.IA)),
               cb.IA: ("NEXT  ⟶  save dates · T-test", self._ia_next),
               cb.TTEST: ("NEXT  ⟶  Confidential", lambda: self.goto(cb.CONF)),
               cb.CONF: ("Save Confidential", self._conf_save)}
        for name in cb.TABS:
            frame = ttk.Frame(self.book, padding=6)
            self.book.add(frame, text=f"  {name}{' ✎' if name in EDITABLE else ''}  ", state="disabled")
            nav = ttk.Frame(frame)
            nav.pack(side="bottom", fill="x", pady=(6, 0))
            text, cmd = nxt[name]
            ttk.Button(nav, text=text, style="Home.TButton", command=cmd).pack(side="right")
            if name in EDITABLE:
                ttk.Label(nav, style="Sub.TLabel", text="Entry boxes (coloured as in the sheet) are always editable."
                          ).pack(side="left")
            scroll = ScrollFrame(frame)
            scroll.pack(fill="both", expand=True)
            sheet = FormSheet(scroll.inner)
            sheet.pack(anchor="nw")
            self.frames[name], self.sheets[name], self.scrolls[name] = frame, sheet, scroll

    # ---------------------------------------------------------------- show
    def clear(self) -> None:
        self.run = None
        for name in cb.TABS:
            self.sheets[name].build_form(None)
            self.book.tab(self.frames[name], state="disabled")

    def show(self, run: cotton.CottonRun, tabs=None, select: str = cb.BD_A) -> None:
        self.run = run
        forms = cb.forms(run)
        for name in tabs or cb.TABS:
            self.sheets[name].build_form(forms[name])
            self.scrolls[name].top()
            self.book.tab(self.frames[name], state="normal")
        self.goto(select)

    def goto(self, name: str) -> None:
        self.book.select(self.frames[name])

    # ---------------------------------------------------------------- NEXT with entries
    def _apply(self, name: str, save_previous: bool, then: str, task: str) -> None:
        run, values = self.run, self.sheets[name].values()
        if run is None:
            return

        def done(r, err):
            if err:
                show_error("Cotton estimate", err)
                return
            self.show(r, tabs=[t for t in cb.TABS if t not in (cb.BD_A, cb.BD_B)], select=then)
            self.page.cotton_done(r)
        self.page.app.run_task(task, lambda _p: cotton.apply(run, values, save_previous), done)

    def _prev_next(self) -> None:
        self._apply(cb.PREV, True, cb.CALC, "Saving previous-year details and calculating…")

    def _ia_next(self) -> None:
        self._apply(cb.IA, False, cb.TTEST, "Saving…")

    def _conf_save(self) -> None:
        self._apply(cb.CONF, False, cb.CONF, "Saving…")
