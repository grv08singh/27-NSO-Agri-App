"""Shared UI of the Module 7 pages: the Season / Sample / Crop picker (one compact row), the view that draws a
page's blocks (title, header fields, tables, notes — the same blocks are written to Excel) and the hand-over
between sub-modules (the selection travels in app.est_ctx when a page's 'next' button is used)."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import pandas as pd

from krishi_soft.modules.m07_estimates import selection
from krishi_soft.ui.components import card
from krishi_soft.ui.table import DataFrameTable
from krishi_soft.ui.theme import FONT, P

CODES, GROUP = "codes", "group"          # crop picker: several 4-digit codes (7.1) / one 2-digit crop (7.2 - 7.4)
CROP_COLUMNS, CROP_ROWS = 4, 3           # tick-box grid of crop codes: columns, visible rows (then it scrolls)


def get_ctx(app) -> dict:
    return getattr(app, "est_ctx", {}) or {}


def set_ctx(app, **values) -> None:
    app.est_ctx = {**get_ctx(app), **values}


def _caption(master, text: str) -> None:
    ttk.Label(master, text=text, style="CardTitle.TLabel", justify="left").pack(side="left", anchor="n",
                                                                                 padx=(0, 8))


class TickGrid(ttk.Frame):
    """Tick boxes in a grid of `columns`, `rows` rows visible, scrolling vertically when there are more."""

    def __init__(self, master, columns: int, rows: int, on_change=None):
        super().__init__(master, style="CardInner.TFrame")
        self.columns, self.rows, self.on_change = columns, rows, on_change
        self.canvas = tk.Canvas(self, highlightthickness=0, background=P["surface"], borderwidth=0)
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.inner = ttk.Frame(self.canvas, style="CardInner.TFrame")
        self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda _e: self._fit())
        for w in (self.canvas, self.inner):
            w.bind("<MouseWheel>", self._wheel)
        self.vars: dict[str, tk.BooleanVar] = {}
        self.buttons: dict[str, ttk.Checkbutton] = {}

    def set_items(self, items: list[tuple[str, str]], selected: bool = False) -> None:
        """items: (value, text)."""
        for w in self.inner.winfo_children():
            w.destroy()
        self.vars, self.buttons = {}, {}
        for value, text in items:
            v = tk.BooleanVar(value=selected)
            b = ttk.Checkbutton(self.inner, text=text, variable=v, style="Card.TCheckbutton", command=self._changed)
            b.bind("<MouseWheel>", self._wheel)
            self.vars[value], self.buttons[value] = v, b
        self.show_only(None)

    def show_only(self, values=None) -> None:
        """Show the items in `values` (None: all), in their order; hidden items are unticked."""
        keep = None if values is None else set(values)
        for w in self.buttons.values():
            w.grid_remove()
        k = 0
        for value, b in self.buttons.items():
            if keep is not None and value not in keep:
                self.vars[value].set(False)
                continue
            b.grid(row=k // self.columns, column=k % self.columns, sticky="w", padx=(0, 14))
            k += 1
        self.canvas.yview_moveto(0)
        self._fit()

    def set_enabled(self, on: bool) -> None:
        for b in self.buttons.values():
            b.configure(state="normal" if on else "disabled")

    def _fit(self) -> None:
        self.inner.update_idletasks()
        w, h = self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()
        kids = [k for k in self.inner.winfo_children() if k.winfo_manager()]
        row_h = kids[0].winfo_reqheight() if kids else 24
        self.canvas.configure(width=max(w, 200), height=row_h * self.rows, scrollregion=(0, 0, w, h))
        if h > row_h * self.rows + 2:
            self.bar.pack(side="left", fill="y")
        else:
            self.bar.pack_forget()

    def _wheel(self, e) -> None:
        if self.bar.winfo_ismapped():
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def _changed(self) -> None:
        if self.on_change:
            self.on_change()

    def selected(self) -> list[str]:
        return [k for k, v in self.vars.items() if v.get()]

    def select(self, values) -> None:
        for k, v in self.vars.items():
            v.set(k in set(values))


class Picker(ttk.Frame):
    """Season (one) | Sample (tick boxes, optional) | Crop (tick-box grid of 4-digit codes, or 2-digit crop box),
    side by side in one compact card."""

    def __init__(self, master, crop_mode: str, with_samples: bool, on_change=None):
        super().__init__(master)
        self.crop_mode, self.on_change = crop_mode, on_change
        self.season_codes: dict[str, tuple[str, str]] = {}
        self.crop_values: list[str] = []
        box = card(self, padding=(12, 8))
        box.pack(fill="both", expand=True)
        col = ttk.Frame(box, style="CardInner.TFrame")
        col.pack(side="left", anchor="n")
        _caption(col, "Season")
        self.season_box = ttk.Combobox(col, state="readonly", width=16, font=(FONT, 11))
        self.season_box.pack(side="left", anchor="n")
        self.season_box.bind("<<ComboboxSelected>>", lambda _e: self._season_changed())
        self.samples_grid = None
        if with_samples:
            col = ttk.Frame(box, style="CardInner.TFrame")
            col.pack(side="left", anchor="n", padx=(22, 0))
            _caption(col, "Sample")
            self.samples_grid = TickGrid(col, columns=1, rows=2, on_change=self._changed)
            self.samples_grid.pack(side="left", anchor="n")
        col = ttk.Frame(box, style="CardInner.TFrame")
        col.pack(side="left", anchor="n", padx=(22, 0), fill="x", expand=True)
        if crop_mode == CODES:
            _caption(col, "Crop code(s)\nsame 2-digit crop")
            self.crop_grid = TickGrid(col, columns=CROP_COLUMNS, rows=CROP_ROWS, on_change=self._changed)
            self.crop_grid.pack(side="left", anchor="n")
        else:
            _caption(col, "Crop")
            self.crop_box = ttk.Combobox(col, state="readonly", width=30, font=(FONT, 11))
            self.crop_box.pack(side="left", anchor="n")
            self.crop_box.bind("<<ComboboxSelected>>", lambda _e: self._changed())
        self._st = self._yr = ""

    # ---------------------------------------------------------------- loading
    def reload(self, state: str, year: str) -> None:
        self._st, self._yr = state, year
        seasons = selection.seasons(state, year) if state and year else []
        self.season_codes = {f"{c} · {n}" if n else c: (c, n or c) for c, n in seasons}
        labels = list(self.season_codes)
        self.season_box.configure(values=labels, state="readonly" if labels else "disabled")
        self.season_box.set(labels[0] if labels else "")
        self._season_changed(notify=False)

    def _season_changed(self, notify: bool = True) -> None:
        code = self.season()[0]
        if self.samples_grid is not None:
            samples = selection.samples(self._st, self._yr, code) if code else []
            self.samples_grid.set_items([(s, f"{selection.SAMPLE_NAMES.get(s, s)} ({s})") for s in samples],
                                        selected=True)
        if self.crop_mode == CODES:
            table = selection.crops(self._st, self._yr, code) if code else pd.DataFrame(columns=["CROPCODE"])
            self.crop_values = list(table["CROPCODE"])
            self.crop_grid.set_items([(r["CROPCODE"], f"{r['CROPCODE']} · {r['CROPNAME']}")
                                      for r in table.to_dict("records")])
        else:
            groups = selection.crop_groups(self._st, self._yr, code) if code else []
            groups = [g for g in groups if not selection.is_cotton(g[1])]   # cotton: all of Module 7 in 7.1
            self.crop_values = [cd for cd, _nm, _codes in groups]
            labels = [f"{cd} · {nm}  ({', '.join(codes)})" for cd, nm, codes in groups]
            self.crop_box.configure(values=labels, state="readonly" if labels else "disabled")
            self.crop_box.set("")
        if notify:
            self._changed()

    def _changed(self) -> None:
        if self.on_change:
            self.on_change()

    # ---------------------------------------------------------------- values
    def season(self) -> tuple[str, str]:
        return self.season_codes.get(self.season_box.get(), ("", ""))

    def samples(self) -> list[str]:
        return self.samples_grid.selected() if self.samples_grid is not None else []

    def crops(self) -> list[str]:
        return self.crop_grid.selected() if self.crop_mode == CODES else []

    def crop_cd(self) -> str:
        if self.crop_mode == CODES:
            return selection.crop_cd(self.crops()[0]) if self.crops() else ""
        i = self.crop_box.current()
        return self.crop_values[i] if 0 <= i < len(self.crop_values) else ""

    def apply(self, ctx: dict) -> None:
        """Pre-select the season / samples / crop handed over by another sub-module."""
        for label, (code, _n) in self.season_codes.items():
            if code == ctx.get("season"):
                if self.season_box.get() != label:
                    self.season_box.set(label)
                    self._season_changed(notify=False)
                break
        if self.samples_grid is not None and ctx.get("samples"):
            self.samples_grid.select(ctx["samples"])
        if self.crop_mode == GROUP and ctx.get("crop_cd") in self.crop_values:
            self.crop_box.current(self.crop_values.index(ctx["crop_cd"]))
        elif self.crop_mode == CODES and ctx.get("crops"):
            self.crop_grid.select(ctx["crops"])


def table_tab(notebook: ttk.Notebook, title: str, height: int = 14, **kw) -> DataFrameTable:
    frame = ttk.Frame(notebook, padding=8)
    notebook.add(frame, text=f"  {title}  ")
    t = DataFrameTable(frame, height=height, **kw)
    t.pack(fill="both", expand=True)
    return t


class PageView(ttk.Frame):
    """Draws a page's blocks (excel.py format): title, header fields, tables, notes; a NEXT button below."""

    def __init__(self, master, next_text: str = "", on_next=None, table_height: int = 6):
        super().__init__(master, padding=8)
        self.table_height = table_height
        self.next_btn = None
        if on_next:
            bar = ttk.Frame(self)
            bar.pack(side="bottom", fill="x", pady=(6, 0))
            self.next_btn = ttk.Button(bar, text=next_text, style="Home.TButton", command=on_next)
            self.next_btn.pack(side="right")
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.tables: list[DataFrameTable] = []

    def clear(self) -> None:
        for w in self.body.winfo_children():
            w.destroy()
        self.tables = []

    def show(self, blocks: list) -> None:
        self.clear()
        for block in blocks:
            kind = block[0]
            if kind == "title":
                ttk.Label(self.body, text=block[1], style="Section.TLabel").pack(anchor="w", pady=(0, 4))
            elif kind == "text":
                ttk.Label(self.body, text=block[1], style="Section.TLabel").pack(anchor="w", pady=(6, 2))
            elif kind == "fields":
                self._fields(block[1], block[2] if len(block) > 2 and block[2] else 3)
            elif kind == "table":
                opts = block[2] if len(block) > 2 and isinstance(block[2], dict) else {}
                df: pd.DataFrame = block[1]
                t = DataFrameTable(self.body, height=max(3, min(self.table_height, len(df))))
                t.set_df(df, headings=opts.get("headings"), numbered=opts.get("numbered", False))
                t.pack(fill="both", expand=True, pady=(4, 0))
                self.tables.append(t)

    def _fields(self, pairs, per_row: int) -> None:
        grid = ttk.Frame(self.body, style="Card.TFrame", padding=(10, 6))
        grid.pack(anchor="w", pady=(0, 4))
        for k, (label, value) in enumerate(pairs):
            r, c = divmod(k, per_row)
            ttk.Label(grid, text=label, style="CardSub.TLabel").grid(row=r, column=2 * c, sticky="w", padx=(0 if c == 0 else 18, 6), pady=1)
            ttk.Label(grid, text=value, style="Card.TLabel", font=(FONT, 10, "bold")).grid(row=r, column=2 * c + 1, sticky="w", pady=1)
