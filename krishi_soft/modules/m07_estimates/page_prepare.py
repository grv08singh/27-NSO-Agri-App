"""7.1 Prepare Estimate page: Season | Sample(s) | Crop code(s) + Submit, then the ESTIMATE.accdb pages as tabs:
Basic Data (BD) -> Area Sheet -> Intermediate Table -> Variance -> % S.E. -> Compiled Data, each with NEXT."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.core import lookups, paths
from krishi_soft.modules.m07_estimates import calc, data, prepare, selection
from krishi_soft.modules.m07_estimates.page_common import CODES, PageView, Picker, get_ctx, set_ctx
from krishi_soft.ui.components import open_folder, show_error
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.form_grid import Cell, GridTable, ScrollFrame
from krishi_soft.ui.theme import FONT

AREA_HELP = ("White boxes are for entry.  merge dist code: code of the district whose experiments and area are "
             "added to this district — enter 1 as merge dist code of that district (its row becomes 0).")


class PreparePage(ModulePage):
    title = "Module 7.1 — Prepare Estimate"
    subtitle = ("Yield, variance and standard error of one season, sample(s) and crop code(s) from the validated "
                "schedules (method of ESTIMATE.accdb). Cotton and Kerala whole-year crops come later.")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.prep: prepare.Prepared | None = None
        self.outcome: prepare.Outcome | None = None
        top = ttk.Frame(self)
        top.pack(fill="x")
        self.picker = Picker(top, CODES, with_samples=True, on_change=self._selection_changed)
        self.picker.pack(side="left", fill="y")
        acts = ttk.Frame(top)
        acts.pack(side="left", fill="y", padx=(14, 0))
        ttk.Button(acts, text="Submit", style="Small.Tile.TButton", command=self._submit).pack(anchor="w", fill="x")
        self.open_btn = ttk.Button(acts, text="Open estimates folder", state="disabled", command=self._open_folder)
        self.open_btn.pack(anchor="w", pady=(6, 0), fill="x")

        bottom = ttk.Frame(self)                     # packed before the tabs so it is never pushed off screen
        bottom.pack(side="bottom", fill="x", pady=(6, 0))
        self.next_btn = ttk.Button(bottom, text="Information Accompanying  ⟶", style="Home.TButton", state="disabled",
                                   command=self._to_information)
        self.next_btn.pack(side="right", anchor="s")
        msgs = ttk.Frame(bottom)
        msgs.pack(side="left", fill="x", expand=True)
        self.result_lbl = ttk.Label(msgs, style="Section.TLabel")
        self.result_lbl.pack(anchor="w")
        self.status = ttk.Label(msgs, style="Sub.TLabel", justify="left", wraplength=1000)
        self.status.pack(anchor="w", fill="x")
        msgs.bind("<Configure>", lambda e: self.status.configure(wraplength=max(300, e.width - 10)))

        self.book = ttk.Notebook(self)
        self.book.pack(fill="both", expand=True, pady=(10, 0))
        self.views: dict[str, PageView] = {}
        self.views[prepare.BD] = self._view(prepare.BD, "NEXT  ⟶  Area Sheet", lambda: self._goto(prepare.AREA))
        self._area_tab()
        for k, name in enumerate(prepare.REPORTS):
            nxt = prepare.REPORTS[k + 1] if k + 1 < len(prepare.REPORTS) else None
            self.views[name] = self._view(name, f"NEXT  ⟶  {nxt}" if nxt else "",
                                          (lambda n=nxt: self._goto(n)) if nxt else None)
        self.refresh()

    # ---------------------------------------------------------------- tabs
    def _view(self, name: str, next_text: str, on_next) -> PageView:
        v = PageView(self.book, next_text, on_next)
        self.book.add(v, text=f"  {name}  ")
        return v

    def _area_tab(self) -> None:
        area = ttk.Frame(self.book, padding=8)
        self.area_frame = area
        self.book.add(area, text=f"  {prepare.AREA} ✎  ")
        head = ttk.Frame(area)
        head.pack(fill="x")
        ttk.Label(head, text="AREA SHEET", style="Section.TLabel").pack(side="left")
        ttk.Label(head, text=prepare.AREA_NOTE, style="ErrorBanner.TLabel").pack(side="left", padx=(16, 0))
        bar = ttk.Frame(area)
        bar.pack(fill="x", pady=(6, 4))
        self.ratio_entries = {}
        for col in lookups.RATIO_COLUMNS:
            ttk.Label(bar, text=prepare.RATIO_LABELS[col]).pack(side="left")
            e = ttk.Entry(bar, width=9, font=(FONT, 10))
            e.pack(side="left", padx=(4, 14))
            e.bind("<KeyRelease>", lambda _e: self._ratios_typed())
            self.ratio_entries[col] = e
        ttk.Label(bar, text="Prepared by").pack(side="left")
        self.prepared_by = ttk.Entry(bar, width=20, font=(FONT, 10))
        self.prepared_by.pack(side="left", padx=(4, 14))
        ttk.Label(bar, style="Sub.TLabel", text="(ratios are copied to every district and saved to crop_info.csv)"
                  ).pack(side="left")
        ttk.Label(area, style="Sub.TLabel", text=AREA_HELP).pack(anchor="w")
        nav = ttk.Frame(area)
        nav.pack(side="bottom", fill="x", pady=(6, 0))
        scroll = ScrollFrame(area)
        scroll.pack(fill="both", expand=True, pady=(4, 0))
        self.area_scroll = scroll
        self.area_grid = GridTable(scroll.inner, on_edit=lambda _k: self._stale(), on_commit=self._area_committed)
        self.area_grid.pack(anchor="nw")
        self.sheet_df = None
        self.calc_btn = ttk.Button(nav, text="NEXT  ⟶  calculate (Intermediate Table)", style="Home.TButton",
                                   state="disabled", command=self._calculate)
        self.calc_btn.pack(side="right")

    def _tab(self, name: str):
        return self.area_frame if name == prepare.AREA else self.views[name]

    def _goto(self, name: str) -> None:
        self.book.select(self._tab(name))

    def _enable(self, names, on: bool) -> None:
        for n in names:
            self.book.tab(self._tab(n), state="normal" if on else "disabled")

    # ---------------------------------------------------------------- context
    def refresh(self) -> None:
        self.picker.reload(self.state, self.year)
        self._clear()

    def on_show(self) -> None:
        ctx = get_ctx(self.app)
        if ctx.get("crops") and not self.prep:
            self.picker.apply(ctx)

    def _selection_changed(self) -> None:
        if self.prep or self.outcome:
            self._clear()

    def _clear(self) -> None:
        self.prep = self.outcome = None
        for v in self.views.values():
            v.clear()
        self.area_grid.build([])
        self.sheet_df = None
        self.book.select(self.views[prepare.BD])
        self._enable(prepare.PAGES, False)
        self.calc_btn.configure(state="disabled")
        self.next_btn.configure(state="disabled")
        self.result_lbl.configure(text="")
        self.status.configure(text="Tick a season's sample(s) and crop code(s), then Submit.", style="Sub.TLabel")

    def _stale(self) -> None:
        """The area sheet changed after a calculation: the report pages are out of date."""
        if self.outcome:
            self.outcome = None
            for n in prepare.REPORTS:
                self.views[n].clear()
            self._enable(prepare.REPORTS, False)
            self.next_btn.configure(state="disabled")
            self.result_lbl.configure(text="Area sheet changed — click NEXT on the Area Sheet to recalculate")

    def _selection(self) -> selection.Selection:
        code, name = self.picker.season()
        return selection.make_selection(code, name, self.picker.samples(), self.picker.crops())

    def _open_folder(self) -> None:
        open_folder(paths.estimates_dir(self.state, self.year, self._selection().season_name))

    # ---------------------------------------------------------------- Submit -> BD + Area Sheet
    def _submit(self) -> None:
        sel = self._selection()
        state, year = self.state, self.year

        def done(prep, err):
            if err:
                show_error("Prepare Estimate", err)
                return
            self._show_prepared(prep)
        self.app.run_task("Loading experiments…", lambda _p: prepare.prepare(state, year, sel), done)

    def _show_prepared(self, prep: prepare.Prepared) -> None:
        self._clear()
        self.prep = prep
        self.views[prepare.BD].show([("title", "ESTIMATE BD"),
                                     ("table", prep.basic_data, {"headings": data.BD_CAPTIONS})])
        for col, e in self.ratio_entries.items():
            e.delete(0, "end")
            e.insert(0, prep.ratios.get(col, ""))
        self._set_sheet(prep.area_sheet)
        self._enable([prepare.BD, prepare.AREA], True)
        self.book.select(self.views[prepare.BD])
        self.calc_btn.configure(state="normal")
        self.open_btn.configure(state="normal")
        c = prep.counts
        todo = prep.missing
        self.status.configure(style="StatusError.TLabel" if todo else "Sub.TLabel", text=(
            f"{prep.sel.sample_label} · {', '.join(prep.sel.crops)} {prep.crop_nm} — planned {c['PLANNED']}, "
            f"analysed {c['ANALYSED']}, missed {c['MISSED']}, lost {c['LOST']}, rejected {c['REJECTED']}."
            + (f"\nEnter {', '.join(todo)} on the Area Sheet." if todo else "\nCheck the BD, then NEXT.")
            + ("\n" + "\n".join(prep.warnings) if prep.warnings else "")))

    def _set_sheet(self, sheet) -> None:
        """Draw the area sheet: entry boxes for area, merge dist code / name; crop code read-only. The ratios are
        not shown per district (the same for every row: the ratio boxes above; 0 for merge dist code 1)."""
        self.sheet_df = sheet.reset_index(drop=True).copy()
        rows = [[Cell(calc.SHEET_CAPTIONS[c], kind="head") for c in prepare.AREA_SHOWN]]
        for i, r in self.sheet_df.iterrows():
            rows.append([Cell(str(r[c]), key=f"{i}|{c}", edit=c in prepare.AREA_EDITABLE,
                              anchor="w" if c in ("DISTRICTNAME", "MERGE_NAME") else "center")
                         for c in prepare.AREA_SHOWN])
        self.area_grid.build(rows)
        self.area_scroll.top()

    def _sheet(self):
        """The area sheet as typed; every district gets the ratios of the boxes above (0 for merge dist code 1)."""
        df = self.sheet_df.copy()
        ratios = self._ratios()
        for i in range(len(df)):
            for c in prepare.AREA_EDITABLE:
                df.at[i, c] = self.area_grid.get(f"{i}|{c}")
            for c in calc.SHEET_RATIOS:
                df.at[i, c] = "0" if df.at[i, "MERGE_CODE"] == calc.MERGED_AWAY else ratios[c]
        return df

    def _ratios(self) -> dict[str, str]:
        return {k: e.get().strip() for k, e in self.ratio_entries.items()}

    def _ratios_typed(self) -> None:
        if not self.prep or self.sheet_df is None:
            return
        self._stale()

    def _area_committed(self, key: str) -> None:
        """Like the Access form when a merge dist code is entered: another district's code fills the merge district
        name (still editable); code 1 (merged away: ratios 0) is applied in _sheet()."""
        i, col = key.split("|")
        if col != "MERGE_CODE":
            return
        g = lambda c: self.area_grid.get(f"{i}|{c}")
        code = g("MERGE_CODE")
        names = dict(zip(self.sheet_df["DISTRICT"], self.sheet_df["DISTRICTNAME"]))
        if code != calc.MERGED_AWAY:
            if code in names and g("MERGE_NAME") != names[code]:
                self.area_grid.set(f"{i}|MERGE_NAME", names[code])
            elif not code:
                self.area_grid.set(f"{i}|MERGE_NAME", "")

    # ---------------------------------------------------------------- NEXT on the Area Sheet -> reports
    def _calculate(self) -> None:
        if not self.prep:
            return
        prep, state, year = self.prep, self.state, self.year
        sheet = self._sheet()
        ratios = self._ratios()
        by = self.prepared_by.get().strip()

        def done(out, err):
            if err:
                show_error("Calculate estimate", err)
                return
            self.outcome = out
            final = next(b[1] for b in out.pages[prepare.AREA] if b[0] == "table")
            for i, r in final.iterrows():                    # merge district names as used
                self.area_grid.set(f"{i}|MERGE_NAME", r["MERGE_NAME"])
            for name in prepare.REPORTS:
                self.views[name].show(out.pages[name])
            self._enable(prepare.REPORTS, True)
            r = out.result
            self.result_lbl.configure(text=f"Yield {r.yield_} kg/ha   ·   Variance {r.variance_value}   ·   "
                                           f"S.E. {r.se_value}   ·   % S.E. {r.pct_se}   ·   Area {r.area:g}   ·   "
                                           f"Analysed {r.analysed}")
            self.status.configure(style="StatusError.TLabel" if prep.warnings else "StatusOk.TLabel",
                                  text=(f"Saved {out.workbook.name} and All_Est_Values.csv." +
                                        ("\n" + "\n".join(prep.warnings) if prep.warnings else "")))
            self._goto(prepare.INTER)
            self.next_btn.configure(state="normal")
        self.app.run_task("Calculating estimate…",
                          lambda _p: prepare.calculate(state, year, prep, sheet, ratios, by), done)

    def _to_information(self) -> None:
        sel = self.prep.sel
        set_ctx(self.app, season=sel.season, season_name=sel.season_name, samples=list(sel.samples),
                crops=list(sel.crops), crop_cd=sel.crop_cd)
        self.app.workspace.show_module("7.2")
