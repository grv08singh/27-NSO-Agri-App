"""DataFrameTable: a ttk.Treeview showing a DataFrame — sortable, single-row select, optional editable cells.

A wide table never widens the page: the table asks for at most REQ_W design pixels of width (it still fills the room
its page gives it) and its own horizontal scroll bar shows the rest (README §5.2)."""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable

import pandas as pd

from krishi_soft.ui.scaling import px
from krishi_soft.ui.theme import FONT, P

RED_BG, RED_FG = "#F8CBCB", "#7A0000"   # a row to look at (REJ = 1 ...): set_df(red_when=...)

MIN_W, MAX_W = 50, 640          # design pixels (px)
REQ_W = 480                     # widest the table asks its page to be (design px); wider tables scroll inside


class DataFrameTable(ttk.Frame):
    def __init__(self, master, height: int = 12, on_select: Callable[[int | None], None] | None = None,
                 on_change: Callable[[], None] | None = None, fit: bool = False, multi: bool = False):
        """fit=True: columns shrink to the visible width (never below their heading / contents) instead
        of needing a horizontal scroll — for narrow side-by-side tables.
        multi=True: several rows can be selected (Ctrl / Shift + click); see selected_indices()."""
        super().__init__(master)
        self.fit = fit
        self.red_when: Callable[[dict], bool] | None = None   # rows shown in red (set_df red_when)
        self.hidden: list[str] = []
        self.df = pd.DataFrame()
        self.editable: set[str] = set()
        self.editing_enabled = False
        self.on_select, self.on_change = on_select, on_change
        self.headings: dict[str, str] = {}
        self.numbered = False
        self.last_edit: tuple[int, str] | None = None      # (row, column) of the latest edit, for on_change
        self._entry: tk.Entry | None = None
        self._sort_desc: dict[str, bool] = {}

        self.tree = ttk.Treeview(self, show="headings", height=height, selectmode="extended" if multi else "browse")
        ys = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        xs = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        # tag priority = creation order: later tags win (odd < editable < changed)
        self.tree.tag_configure("odd", background=P["row_alt"])
        self.tree.tag_configure("editable", background=P["editable"])
        self.tree.tag_configure("changed", background=P["changed"])
        self.tree.tag_configure("red", background=RED_BG, foreground=RED_FG)
        self.grid_propagate(False)                           # the size asked for: _request()
        self._request()
        self.tree.bind("<<TreeviewSelect>>", self._selected)
        self.tree.bind("<Double-1>", self._begin_edit)

    # ---------------------------------------------------------------- data
    def _request(self) -> None:
        """Ask for the columns' width (at most REQ_W) and the rows' height; Treeview alone would ask for the sum of
        its column widths and so widen the whole page."""
        shown = self.tree["displaycolumns"]
        shown = self.tree["columns"] if not shown or shown[0] == "#all" else shown
        cols = sum(int(self.tree.column(c, "width")) for c in shown) + px(22)
        width = min(cols, px(REQ_W))
        height = self.tree.winfo_reqheight() + px(18)
        self.configure(width=max(px(MIN_W) * 2, width), height=height)

    def set_df(self, df: pd.DataFrame, editable: list[str] | None = None, hidden: list[str] | None = None,
               headings: dict[str, str] | None = None, numbered: bool = False,
               red_when: Callable[[dict], bool] | None = None) -> None:
        """hidden: columns kept in self.df (e.g. a UID) but not shown. headings: caption shown for a column
        (default the column name); numbered: captions prefixed with the column number (1), (2) ...
        red_when(row as dict) -> True: the row is shown in red (kept when sorting)."""
        self._end_edit(commit=False)
        self.red_when = red_when
        self.headings, self.numbered = dict(headings or {}), numbered
        self.df = df.reset_index(drop=True).astype(str).copy()
        self.editable = set(editable or [])
        cols = list(self.df.columns)
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = cols
        sample = self.df.head(200)
        body_f, head_f = tkfont.Font(font=(FONT, 10)), tkfont.Font(font=(FONT, 10, "bold"))
        for k, c in enumerate(cols, start=1):
            label = self.headings.get(c, c)
            label = f"({k}) {label}" if numbered else label
            label = f"{label} ✎" if c in self.editable else label
            longest = max([body_f.measure(v) for v in sample[c]], default=0)
            width = max(head_f.measure(label) + px(28), longest + px(20))
            self.tree.heading(c, text=label, command=lambda c=c: self._sort(c))
            if self.fit:
                tight = max(head_f.measure(label) + px(22), longest + px(12), px(30))   # heading padding 2 x 6 + border
                self.tree.column(c, width=tight, minwidth=tight, stretch=True)
            else:
                self.tree.column(c, width=max(px(MIN_W), min(px(MAX_W), width)), stretch=False)
        self.hidden = [c for c in (hidden or []) if c in cols]
        self.tree["displaycolumns"] = [c for c in cols if c not in self.hidden] if self.hidden else "#all"
        for i, row in enumerate(self.df.to_dict("records")):
            tags = ("odd",) if i % 2 else ()
            if red_when is not None and red_when(row):
                tags += ("red",)
            self.tree.insert("", "end", iid=str(i), values=list(row.values()), tags=tags)
        self._request()

    def set_cell(self, row: int, col: str, value: str) -> None:
        """Change one cell (screen and self.df) without calling on_change."""
        value = str(value)
        if self.df.at[row, col] == value:
            return
        self.df.at[row, col] = value
        self.tree.set(str(row), col, value)
        self.tree.item(str(row), tags=tuple(set(self.tree.item(str(row), "tags")) | {"changed"}))

    def clear(self) -> None:
        self.set_df(pd.DataFrame())

    def selected_index(self) -> int | None:
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def selected_indices(self) -> list[int]:
        """Row positions in self.df of every selected row."""
        return sorted(int(i) for i in self.tree.selection())

    def select_all(self) -> None:
        self.tree.selection_set(self.tree.get_children())

    def set_editing(self, on: bool) -> None:
        self.editing_enabled = on
        for iid in self.tree.get_children():
            tags = set(self.tree.item(iid, "tags"))
            tags.discard("editable")
            if on and self.editable:
                tags.add("editable")
            self.tree.item(iid, tags=tuple(tags))

    # ---------------------------------------------------------------- events
    def _selected(self, _e=None) -> None:
        if self.on_select:
            self.on_select(self.selected_index())

    def _sort(self, col: str) -> None:
        if self.editing_enabled or self.df.empty:
            return
        desc = not self._sort_desc.get(col, True)
        self._sort_desc[col] = desc
        num = pd.to_numeric(self.df[col], errors="coerce")
        key = (lambda s: pd.to_numeric(s, errors="coerce")) if num.notna().all() else None
        self.set_df(self.df.sort_values(col, ascending=not desc, key=key, kind="stable"), list(self.editable),
                    self.hidden, self.headings, self.numbered, self.red_when)

    def _begin_edit(self, event) -> None:
        if not self.editing_enabled or self.tree.identify("region", event.x, event.y) != "cell":
            return
        iid = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)
        if not iid or not col_id:
            return
        shown = self.tree["displaycolumns"]
        shown = self.tree["columns"] if not shown or shown[0] == "#all" else shown    # hidden columns skipped
        col = shown[int(col_id[1:]) - 1]
        if col not in self.editable:
            return
        x, y, w, h = self.tree.bbox(iid, col_id)
        self._end_edit(commit=True)
        e = tk.Entry(self.tree)
        e.insert(0, self.tree.set(iid, col))
        e.select_range(0, "end")
        e.place(x=x, y=y, width=w, height=h)
        e.focus_set()
        e.bind("<Return>", lambda _e: self._end_edit(True))
        e.bind("<Escape>", lambda _e: self._end_edit(False))
        e.bind("<FocusOut>", lambda _e: self._end_edit(True))
        self._entry, self._edit_cell = e, (iid, col)

    def _end_edit(self, commit: bool) -> None:
        e = self._entry
        if e is None:
            return
        self._entry = None
        iid, col = self._edit_cell
        value = e.get().strip()
        e.destroy()
        if commit and value != self.tree.set(iid, col):
            self.tree.set(iid, col, value)
            self.df.at[int(iid), col] = value
            self.tree.item(iid, tags=tuple(set(self.tree.item(iid, "tags")) | {"changed"}))
            self.last_edit = (int(iid), col)
            if self.on_change:
                self.on_change()
