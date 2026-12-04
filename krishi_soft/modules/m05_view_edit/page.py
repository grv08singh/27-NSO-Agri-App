"""Module 5 page: search Master List -> select a row -> View Schedule (tabs per block) -> Edit / Save / Export."""
from __future__ import annotations

import os
from tkinter import messagebox, ttk

from krishi_soft.core.repo import RC7
from krishi_soft.modules.m05_view_edit import service
from krishi_soft.ui.components import card, show_error
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.table import DataFrameTable

FIELD_LABELS = [("SESON", "Season Code (SESON)"), ("ST", "Sample Code (ST)"), ("CROPCODE", "Crop Code (4-digit)"),
                ("DIST", "District Code (DIST)"), ("VILL", "Village Code (VILL)")]
BLOCK_TITLES = {RC7: "RC7", "Sch20Block5p1": "Block 5.1 ✎", "Sch20Block9P1": "Block 9.1 ✎"}


class ViewEditPage(ModulePage):
    title = "Module 5 — View and Edit Schedules"
    subtitle = "Leave fields empty to list all schedules. Select one row, then View Schedule."

    def __init__(self, master, app):
        super().__init__(master, app)
        self.results = None
        self.uid = ""
        self.tables: dict[str, DataFrameTable] = {}
        self.search_frame = ttk.Frame(self)
        self.view_frame = ttk.Frame(self)
        self._build_search()
        self._build_view()
        self.search_frame.pack(fill="both", expand=True)

    # ---------------------------------------------------------------- search
    def _build_search(self) -> None:
        f = self.search_frame
        form = card(f)
        form.pack(anchor="w", fill="x")
        self.vars = {}
        for i, (key, label) in enumerate(FIELD_LABELS):
            ttk.Label(form, text=label, style="Card.TLabel").grid(row=0, column=i, sticky="w", padx=(0, 12))
            e = ttk.Entry(form, width=14)
            e.grid(row=1, column=i, sticky="w", padx=(0, 12), pady=(4, 0))
            e.bind("<Return>", lambda _e: self._submit())
            self.vars[key] = e
        ttk.Button(form, text="Submit", style="Home.TButton", command=self._submit).grid(
            row=1, column=len(FIELD_LABELS), padx=6, pady=(4, 0))
        self.count_label = ttk.Label(f, style="Sub.TLabel")
        self.count_label.pack(anchor="w", pady=(10, 2))
        # 'View Schedule' sits in the page's fixed footer, under the scrolled area: always fully visible at the
        # bottom, whatever the Windows scaling, the resolution or the window size (owner, 2026-12-04, F47)
        self.view_btn = ttk.Button(self.footer(), text="View Schedule  ⟶", style="Small.Tile.TButton",
                                   state="disabled", command=self._view)
        self.view_btn.pack(side="left")                    # left: in view even when the page scrolls sideways
        self.list_table = DataFrameTable(f, height=4, on_select=self._on_select)   # asks for 4 rows, fills the rest
        self.list_table.pack(fill="both", expand=True)

    def _submit(self) -> None:
        filters = {k: e.get() for k, e in self.vars.items()}
        try:
            self.results = service.search(self.state, self.year, filters)
        except Exception as e:
            show_error("Search failed", e)
            return
        self.list_table.set_df(self.results)
        received = (self.results["RECEIVED"] == "Yes").sum() if len(self.results) else 0
        self.count_label.configure(text=f"{len(self.results)} schedules in the Master List, {received} received")
        self.view_btn.configure(state="disabled")

    def _on_select(self, idx) -> None:
        self.view_btn.configure(state="normal" if idx is not None else "disabled")

    # ---------------------------------------------------------------- schedule view
    def _build_view(self) -> None:
        f = self.view_frame
        bar = ttk.Frame(f)
        bar.pack(fill="x")
        ttk.Button(bar, text="⟵ Back", command=self._back).pack(side="left")
        self.edit_btn = ttk.Button(bar, text="Edit", command=self._edit)
        self.edit_btn.pack(side="left", padx=8)
        self.save_btn = ttk.Button(bar, text="Save", command=self._save)
        ttk.Button(bar, text="Export to Word", command=self._export).pack(side="right")
        self.uid_label = ttk.Label(f, style="Title.TLabel")
        self.uid_label.pack(anchor="w", pady=(10, 4))
        self.notebook = ttk.Notebook(f)
        self.notebook.pack(fill="both", expand=True)

    def _view(self) -> None:
        idx = self.list_table.selected_index()
        if idx is None:
            return
        self.uid = self.list_table.df.at[idx, "UID"]
        self._load_schedule()
        self.search_frame.pack_forget()
        self.view_btn.pack_forget()                        # the footer button belongs to the search list
        self.view_frame.pack(fill="both", expand=True)

    def _load_schedule(self) -> None:
        sched = service.load_schedule(self.state, self.year, self.uid)
        for t in self.notebook.tabs():
            self.notebook.forget(t)
        self.tables = {}
        self.save_btn.pack_forget()
        self.edit_btn.configure(state="normal" if RC7 in sched else "disabled")
        self.uid_label.configure(text=f"UID {self.uid}" + ("" if RC7 in sched else "   (not received)"))
        for t, df in sched.items():
            tbl = DataFrameTable(self.notebook, height=10, on_change=self._changed)
            tbl.set_df(df, service.editable_columns(t, df))
            self.notebook.add(tbl, text=BLOCK_TITLES.get(t, t.replace("Sch20", "")))
            self.tables[t] = tbl

    def _edit(self) -> None:
        for t in service.EDITABLE_TABLES:
            if t in self.tables:
                self.tables[t].set_editing(True)
        first = next((t for t in service.EDITABLE_TABLES if t in self.tables), None)
        if first:
            self.notebook.select(self.tables[first])
        self.edit_btn.configure(state="disabled")

    def _changed(self) -> None:
        if not self.save_btn.winfo_ismapped():
            self.save_btn.pack(side="left")

    def _save(self) -> None:
        edited = {t: self.tables[t].df for t in service.EDITABLE_TABLES if t in self.tables}
        try:
            changes = service.save_edits(self.state, self.year, self.uid, edited)
        except Exception as e:
            show_error("Save failed", e)
            return
        lines = [f"{c['TABLE']} {c['FIELD']}: {c['OLD']} → {c['NEW']}" for c in changes]
        messagebox.showinfo("Saved", "Saved:\n" + "\n".join(lines) +
                            "\n\nRun Validate Schedules again for this schedule." if lines else "No changes")
        self._load_schedule()

    def _export(self) -> None:
        try:
            path = service.export_docx(self.state, self.year, self.uid)
        except Exception as e:
            show_error("Export failed", e)
            return
        if messagebox.askyesno("Exported", f"Saved to\n{path}\n\nOpen it now?"):
            os.startfile(path)

    def _back(self) -> None:
        self.view_frame.pack_forget()
        self.search_frame.pack(fill="both", expand=True)
        if not self.view_btn.winfo_manager():
            self.view_btn.pack(side="left")

    def refresh(self) -> None:
        self._back()
        self.list_table.clear()
        self.count_label.configure(text="")
        self.view_btn.configure(state="disabled")
