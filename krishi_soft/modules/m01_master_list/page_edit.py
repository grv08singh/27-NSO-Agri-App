"""Module 1.2 Edit Districts and 1.3 Edit Crops (logic: edit_info.py), each in its own window opened from the Home
page's boxes (open_editor; owner, 2026-12-02, F45).

State code dropdown (1.3 also a Season dropdown, F46) -> Submit (enabled once picked) -> the state's rows; picking a row puts it in the form
below, 'Add new row' starts a blank one. Only the editable fields can be typed in; Save is enabled while the
required fields are filled. Problems of a save (a key used by another row …) are shown in red under the form.
Rows can be selected several at a time (Ctrl / Shift + click) and deleted after a confirmation (F47).
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from krishi_soft.modules.m01_master_list import edit_info as ei
from krishi_soft.ui.components import card
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.scaling import fit_geometry, px
from krishi_soft.ui.scroll import FitScroll
from krishi_soft.ui.table import DataFrameTable
from krishi_soft.ui.theme import P

FORM_COLUMNS = 5                                   # fields per line of the form


class _InfoEditPage(ModulePage):
    columns: list[str] = []                        # shown on screen, in this order
    file_label = ""

    def __init__(self, master, app):
        super().__init__(master, app)
        self.codes: list[str] = []
        self.state_code = ""                       # the state whose rows are shown
        self.row: int | None = None                # ROW being edited (None: a new row)
        self.original: dict | None = None
        self.active = False                        # a row is in the form

        top = card(self)
        top.pack(anchor="w", fill="x")
        ttk.Label(top, text="State code", style="CardTitle.TLabel").pack(side="left")
        self.state_box = ttk.Combobox(top, state="readonly", width=30)
        self.state_box.pack(side="left", padx=(px(10), px(10)))
        self.state_box.bind("<<ComboboxSelected>>", lambda _e: self._state_picked())
        self.add_filters(top)
        self.submit_btn = ttk.Button(top, text="Submit", style="Small.Tile.TButton", state="disabled",
                                     command=self._submit)
        self.submit_btn.pack(side="left")
        self.file_hint = ttk.Label(top, style="CardSub.TLabel")
        self.file_hint.pack(side="left", padx=px(14))

        self.body = ttk.Frame(self)
        self.heading = ttk.Label(self.body, style="Section.TLabel")
        self.heading.pack(anchor="w", pady=(px(14), px(4)))
        self.table = DataFrameTable(self.body, height=8, on_select=self._picked, multi=True)
        self.table.pack(fill="both", expand=True)

        bar = ttk.Frame(self.body)
        bar.pack(anchor="w", fill="x", pady=(px(10), px(4)))
        ttk.Button(bar, text="Add new row", command=self._new_row).pack(side="left")
        self.delete_btn = ttk.Button(bar, text="Delete selected rows", style="Danger.TButton", state="disabled",
                                     command=self._delete)
        self.delete_btn.pack(side="left", padx=(px(8), 0))
        self.form_title = ttk.Label(bar, style="Sub.TLabel")
        self.form_title.pack(side="left", padx=px(14))

        form = card(self.body)
        form.pack(anchor="w", fill="x")
        self.vars: dict[str, tk.StringVar] = {}
        self.entries: dict[str, ttk.Entry] = {}
        for i, c in enumerate(self.columns):
            r, k = divmod(i, FORM_COLUMNS)
            ttk.Label(form, text=c, style="CardSub.TLabel").grid(row=2 * r, column=k, sticky="w", padx=(0, px(10)))
            var = tk.StringVar()
            var.trace_add("write", lambda *_a: self._check())
            e = ttk.Entry(form, textvariable=var, width=18, state="disabled")
            e.grid(row=2 * r + 1, column=k, sticky="we", padx=(0, px(10)), pady=(0, px(8)))
            self.vars[c], self.entries[c] = var, e
        bottom = ttk.Frame(self.body)
        bottom.pack(anchor="w", fill="x", pady=(px(8), 0))
        self.save_btn = ttk.Button(bottom, text="Save", style="Small.Tile.TButton", state="disabled", command=self._save)
        self.save_btn.pack(side="left")
        self.need = ttk.Label(bottom, style="Sub.TLabel")
        self.need.pack(side="left", padx=px(12))
        self.message = ttk.Label(self.body, style="StatusOk.TLabel", justify="left", wraplength=px(950))
        self.message.pack(anchor="w", fill="x", pady=(px(8), 0))
        self.on_show()

    # ---------------------------------------------------------------- to define per page
    def add_filters(self, top: ttk.Frame) -> None:
        """More dropdowns between State code and Submit (1.3: Season)."""

    def _state_picked(self) -> None:
        self.submit_btn.configure(state="normal")

    def heading_text(self, n: int) -> str:
        return f"STATE {self.state_code} — {n} row(s)"

    def rows(self, state: str):
        raise NotImplementedError

    def blank_row(self, state: str) -> dict:
        raise NotImplementedError

    def editable(self, new: bool, row: dict) -> list[str]:
        raise NotImplementedError

    def blanks(self, values: dict) -> list[str]:
        raise NotImplementedError

    def save(self, values: dict) -> list[str]:
        raise NotImplementedError

    def delete(self, picked: list[dict]) -> list[str]:
        raise NotImplementedError

    def describe(self, values: dict) -> str:
        raise NotImplementedError

    # ---------------------------------------------------------------- flow
    def on_show(self) -> None:
        """State list read again (an import may have added states)."""
        try:
            choices = ei.state_choices()
        except ValueError as e:                    # district_info.csv of the earlier layout
            self._say([str(e)])
            choices = []
        self.codes = [c for c, _n in choices]
        self.state_box.configure(values=[f"{c} — {n}" if n else c for c, n in choices])
        self.file_hint.configure(text=self.file_label)

    def _submit(self) -> None:
        i = self.state_box.current()
        if i < 0:
            return
        self.state_code = self.codes[i]
        self._load()
        self._clear_form()
        self.message.configure(text="")

    def _load(self) -> None:
        try:
            df = self.rows(self.state_code)
        except ValueError as e:
            self._say([str(e)])
            return
        self.table.set_df(df, hidden=[ei.ROW])
        self.heading.configure(text=self.heading_text(len(df)))
        self.body.pack(fill="both", expand=True)

    def _picked(self, i: int | None) -> None:
        n = len(self.table.selected_indices())
        self.delete_btn.configure(state="normal" if n else "disabled",
                                  text=f"Delete {n} selected row(s)" if n > 1 else "Delete selected rows")
        if i is None:
            return
        if n > 1:                                  # several rows: to delete, not to edit
            self._clear_form()
            self.form_title.configure(text=f"{n} rows selected — delete them, or pick one row to edit it")
            return
        r = self.table.df.iloc[i].to_dict()
        self.row, self.original = int(r[ei.ROW]), r
        self._fill(r, self.editable(False, r), f"Editing row {self.row + 2} of the file")

    def _new_row(self) -> None:
        if not self.state_code:
            return
        self.table.tree.selection_remove(self.table.tree.selection())
        r = self.blank_row(self.state_code)
        self.row, self.original = None, None
        self._fill(r, self.editable(True, r), f"New row for STATE {self.state_code}")

    def _fill(self, r: dict, editable: list[str], title: str) -> None:
        self.active = True
        for c in self.columns:
            self.entries[c].configure(state="normal")
            self.vars[c].set(r.get(c, ""))
            self.entries[c].configure(state="normal" if c in editable else "readonly")
        self.form_title.configure(text=title)
        self.message.configure(text="")
        self._check()

    def _clear_form(self) -> None:
        self.active, self.row, self.original = False, None, None
        for c in self.columns:
            self.entries[c].configure(state="normal")
            self.vars[c].set("")
            self.entries[c].configure(state="disabled")
        self.form_title.configure(text="Pick a row to edit it, or add a new row")
        self._check()

    def values(self) -> dict:
        return {c: v.get() for c, v in self.vars.items()}

    def _check(self) -> None:
        if not hasattr(self, "save_btn"):
            return
        blank = self.blanks(self.values()) if self.active else []
        self.save_btn.configure(state="normal" if self.active and not blank else "disabled")
        self.need.configure(text=f"Fill {', '.join(blank)} to save" if blank else "")

    def _save(self) -> None:
        values = self.values()
        problems = self.save(values)
        if problems:
            self._say(problems)
            return
        row = self.row
        self._load()
        df = self.table.df
        if row is None and len(df):                # a new row is the last row of the file
            row = int(df[ei.ROW].map(int).max())
        self._select(row)                          # the saved row back in the form (as a row of the file)
        self.message.configure(style="StatusOk.TLabel",
                               text=f"Saved to {self.file_label}: {self.describe(values)}")

    def _delete(self) -> None:
        idx = self.table.selected_indices()
        if not idx:
            return
        picked = [self.table.df.iloc[i].to_dict() for i in idx]
        lines = [self.describe(r) for r in picked[:12]] + ([f"… and {len(picked) - 12} more"] if len(picked) > 12 else [])
        if not messagebox.askyesno("Delete rows", f"Delete {len(picked)} row(s) from {self.file_label}?\n\n"
                                   + "\n".join(f"•  {t}" for t in lines), icon="warning", parent=self):
            return
        try:
            problems = self.delete(picked)
        except ValueError as e:
            problems = [str(e)]
        if problems:
            self.message.configure(style="StatusError.TLabel",
                                   text="Not deleted:\n" + "\n".join(f"•  {p}" for p in problems))
            return
        self._load()
        self._clear_form()
        self.delete_btn.configure(state="disabled", text="Delete selected rows")
        self.message.configure(style="StatusOk.TLabel", text=f"Deleted {len(picked)} row(s) from {self.file_label}.")

    def _select(self, row: int | None) -> None:
        hit = self.table.df.index[self.table.df[ei.ROW] == str(row)] if row is not None else []
        if len(hit):
            self.table.tree.selection_set(str(hit[0]))
            self.table.tree.see(str(hit[0]))
            self._picked(int(hit[0]))

    def _say(self, problems: list[str]) -> None:
        self.message.configure(style="StatusError.TLabel",
                               text="Not saved:\n" + "\n".join(f"•  {p}" for p in problems))


class DistrictsPage(_InfoEditPage):
    title = "Module 1.2 — Edit Districts"
    subtitle = ("The districts of one state in district_info.csv. Edit RO, SRO and district names of a row, or add a "
                "new row (DIST and DIST_LGD typed once). Every field must be filled to save; DIST_LGD and "
                "STATE + DIST must not be used by another row of the file. A saved row gets a TIMESTAMP.")
    columns = ei.DISTRICT_COLUMNS
    file_label = "district_info.csv"

    def rows(self, state):
        return ei.district_rows(state)

    def blank_row(self, state):
        return ei.new_district(state)

    def editable(self, new, row):
        cols = list(ei.DISTRICT_EDITABLE)
        if new:
            cols += ei.DISTRICT_NEW_ROW + [c for c in ("STATE_SHORT", "STATE_NM", "STATE_HNM") if not row.get(c)]
        elif not row.get(ei.lookups.DIST_LGD):
            cols.append(ei.lookups.DIST_LGD)       # a district without a code: the code can be typed
        return cols

    def blanks(self, values):
        return ei.district_blanks(values)

    def save(self, values):
        try:
            return ei.save_district(values, self.row, self.original)
        except ValueError as e:
            return [str(e)]

    def delete(self, picked):
        return ei.delete_districts(picked)

    def describe(self, v):
        return f"STATE {v['STATE']} DIST {v['DIST'].zfill(2)} {v['DIST_NM']} (DIST_LGD {v['DIST_LGD']})"


class CropsPage(_InfoEditPage):
    title = "Module 1.3 — Edit Crops"
    subtitle = ("The crops of one state and season in crop_info.csv. Edit a row or add a new one; CROPCODE must be filled to "
                "save, and STATE + SEASON + CROPCODE + CROPNAME + CROP_CD + CROP_NM must not be used by another row "
                "of the file. A saved row gets a TIMESTAMP.")
    columns = ei.CROP_COLUMNS
    file_label = "crop_info.csv"

    def add_filters(self, top):
        """Season dropdown: the picked state's seasons (crop_info.csv and its Master Lists), shown `1 — KHARIF`;
        Submit is enabled once a state and a season are picked (owner, 2026-12-03, F46)."""
        self.season = ""                           # the season whose rows are shown
        self.season_codes: list[str] = []
        ttk.Label(top, text="Season", style="CardTitle.TLabel").pack(side="left", padx=(px(6), 0))
        self.season_box = ttk.Combobox(top, state="disabled", width=18)
        self.season_box.pack(side="left", padx=(px(10), px(10)))
        self.season_box.bind("<<ComboboxSelected>>", lambda _e: self.submit_btn.configure(state="normal"))

    def _state_picked(self):
        i = self.state_box.current()
        choices = ei.season_choices(self.codes[i]) if i >= 0 else []
        self.season_codes = [c for c, _n in choices]
        self.season_box.set("")
        self.season_box.configure(values=[f"{c} — {n}" if n else c for c, n in choices],
                                  state="readonly" if choices else "disabled")
        if len(choices) == 1:
            self.season_box.current(0)
        self.submit_btn.configure(state="normal" if self.season_box.current() >= 0 else "disabled")
        self.file_hint.configure(text=self.file_label if choices else
                                 f"{self.file_label}: no season of this state here or in its Master Lists")

    def _submit(self):
        j = self.season_box.current()
        if j < 0:
            return
        self.season, self.season_label = self.season_codes[j], self.season_box.get()
        super()._submit()

    def heading_text(self, n):
        return f"STATE {self.state_code} · SEASON {self.season_label} — {n} row(s)"

    def rows(self, state):
        return ei.crop_rows(state, self.season)

    def blank_row(self, state):
        return ei.new_crop(state, self.season)

    def editable(self, new, row):
        return list(ei.CROP_EDITABLE)

    def blanks(self, values):
        return ei.crop_blanks(values)

    def save(self, values):
        return ei.save_crop(values, self.row, self.original)

    def delete(self, picked):
        return ei.delete_crops(picked)

    def describe(self, v):
        return f"STATE {v['STATE']} SEASON {v['SEASON']} CROPCODE {v['CROPCODE']} {v['CROPNAME']}"


_windows: dict[type, tk.Toplevel] = {}


def open_editor(owner: tk.Misc, page_cls: type) -> tk.Toplevel:
    """1.2 / 1.3 in a window of its own (owner = the Home frame, its .app the main window); one window per editor —
    an open one is brought to the front with its state list read again."""
    win = _windows.get(page_cls)
    if win is not None and win.winfo_exists():
        win.deiconify()
        win.lift()
        win.focus_force()
        win.page.on_show()
        return win
    root = owner.winfo_toplevel()
    win = tk.Toplevel(root)
    win.title(f"Krishi-Soft — {page_cls.title}")
    fit_geometry(win, 1250, 820)
    win.configure(background=P["bg"])
    holder = FitScroll(win)                          # the page scrolls when the window is small
    holder.pack(fill="both", expand=True)
    win.page = page_cls(holder.inner, owner.app)
    win.page.pack(fill="both", expand=True)
    win.transient(root)
    _windows[page_cls] = win
    return win
