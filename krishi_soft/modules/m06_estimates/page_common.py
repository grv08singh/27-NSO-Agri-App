"""Shared UI of the Module 7 pages: the Season / Sample / Crop picker (the Module 6 selection panel), the view that draws a
page's blocks (title, header fields, tables, notes — the same blocks are written to Excel) and the hand-over
between sub-modules (the selection travels in app.est_ctx when a page's 'next' button is used)."""
from __future__ import annotations

from tkinter import messagebox, ttk

import pandas as pd

from krishi_soft.modules.m07_estimates import data, selection
from krishi_soft.ui.tickgrid import TickGrid  # noqa: F401  (shared tick-box grid)
from krishi_soft.ui.selection_panel import MANY, ONE, SelectionPanel
from krishi_soft.ui.table import DataFrameTable
from krishi_soft.ui.theme import FONT, P

CODES, GROUP = "codes", "group"          # crop picker: several 4-digit codes (7.1) / one 2-digit crop (7.2 - 7.4)
CROP_COLUMNS, CROP_ROWS = 3, 3           # crop-code tick boxes (7.1): columns, visible rows (then it scrolls)
GROUP_COLUMNS = 2                        # 2-digit crop radio buttons (7.2 - 7.4): columns


def get_ctx(app) -> dict:
    return getattr(app, "est_ctx", {}) or {}


def set_ctx(app, **values) -> None:
    app.est_ctx = {**get_ctx(app), **values}


class Picker(ttk.Frame):
    """Season | Sample | Crop — the selection panel of Module 6 (ui/selection_panel); on arrival the first season is
    selected, its samples and crops are not.
    CODES (7.1): sample tick boxes, crop-code tick boxes (4-digit; no Select All / Clear All — page_prepare shows only
    the ticked code's 2-digit crop).
    GROUP (7.2): sample tick boxes, one 2-digit crop (radio buttons); without samples (7.3, 7.4): season and crop."""

    def __init__(self, master, crop_mode: str, with_samples: bool, on_change=None):
        super().__init__(master)
        self.crop_mode, self.on_change = crop_mode, on_change
        self.season_names: dict[str, str] = {}
        self.crop_values: list[str] = []
        codes = crop_mode == CODES
        self.panel = SelectionPanel(self, samples=MANY if with_samples else None, crops=MANY if codes else ONE,
                                    crop_title="Crop(s)" if codes else "Crop",
                                    crop_columns=CROP_COLUMNS if codes else GROUP_COLUMNS, crop_rows=CROP_ROWS,
                                    on_season=self._season_changed, on_change=self._changed, bulk=not codes)
        self.panel.pack(fill="both", expand=True)
        self.samples_grid = self.panel.sample_grid
        self.crop_grid = self.panel.crop_grid
        self._st = self._yr = ""

    # ---------------------------------------------------------------- loading
    def reload(self, state: str, year: str) -> None:
        """Year / State changed: the seasons of the Master List, the first one selected (samples / crops not)."""
        self._st, self._yr = state, year
        seasons = selection.seasons(state, year) if state and year else []
        self.season_names = {c: n or c for c, n in seasons}
        self.crop_values = []
        self.panel.set_seasons([(c, f"{c} · {n}" if n else c) for c, n in seasons])
        self.panel.select_first()

    def _season_changed(self) -> None:
        """A season chosen: its samples and crops, none selected."""
        code = self.panel.season()
        if self.samples_grid is not None:
            samples = selection.samples(self._st, self._yr, code) if code else []
            self.panel.set_samples([(s, f"{selection.SAMPLE_NAMES.get(s, s)} ({s})") for s in samples])
        if self.crop_mode == CODES:
            table = selection.crops(self._st, self._yr, code) if code else pd.DataFrame(columns=["CROPCODE"])
            self.crop_values = list(table["CROPCODE"])
            self.panel.set_crops([(r["CROPCODE"], f"{r['CROPCODE']} · {r['CROPNAME']}")
                                  for r in table.to_dict("records")])
        else:
            groups = selection.crop_groups(self._st, self._yr, code) if code else []
            groups = [g for g in groups if not selection.is_cotton(g[1])]   # cotton: all of Module 7 in 7.1
            self.crop_values = [cd for cd, _nm, _codes in groups]
            self.panel.set_crops([(cd, f"{cd} · {nm}  ({', '.join(codes)})") for cd, nm, codes in groups])

    def _changed(self) -> None:
        if self.on_change:
            self.on_change()

    # ---------------------------------------------------------------- values
    def season(self) -> tuple[str, str]:
        code = self.panel.season()
        return (code, self.season_names.get(code, code)) if code else ("", "")

    def samples(self) -> list[str]:
        return self.panel.samples()

    def crops(self) -> list[str]:
        return self.panel.crops() if self.crop_mode == CODES else []

    def crop_cd(self) -> str:
        if self.crop_mode == CODES:
            return selection.crop_cd(self.crops()[0]) if self.crops() else ""
        return self.panel.crop()

    def apply(self, ctx: dict) -> None:
        """Pre-select the season / samples / crop handed over by another sub-module."""
        if ctx.get("season") in self.season_names:
            self.panel.select_season(ctx["season"])
        if self.samples_grid is not None and ctx.get("samples"):
            self.panel.select_samples(ctx["samples"])
        if self.crop_mode == GROUP and ctx.get("crop_cd") in self.crop_values:
            self.panel.select_crops([ctx["crop_cd"]])
        elif self.crop_mode == CODES and ctx.get("crops"):
            self.panel.select_crops(ctx["crops"])


def warn_not_validated(err: BaseException, status: ttk.Label | None = None) -> bool:
    """The estimate was refused because schedules of the crop are not validated: say so on the page (status line,
    in red) and in a warning box; False for any other error."""
    if not isinstance(err, data.NotValidated):
        return False
    if status is not None:
        status.configure(style="StatusError.TLabel", text=str(err))
    messagebox.showwarning("Validate the schedules first", str(err))
    return True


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
                t.set_df(df, headings=opts.get("headings"), numbered=opts.get("numbered", False),
                         red_when=opts.get("red_when"))
                t.pack(fill="both", expand=True, pady=(4, 0))
                self.tables.append(t)

    def _fields(self, pairs, per_row: int) -> None:
        grid = ttk.Frame(self.body, style="Card.TFrame", padding=(10, 6))
        grid.pack(anchor="w", pady=(0, 4))
        for k, (label, value) in enumerate(pairs):
            r, c = divmod(k, per_row)
            ttk.Label(grid, text=label, style="CardSub.TLabel").grid(row=r, column=2 * c, sticky="w", padx=(0 if c == 0 else 18, 6), pady=1)
            ttk.Label(grid, text=value, style="Card.TLabel", font=(FONT, 10, "bold")).grid(row=r, column=2 * c + 1, sticky="w", pady=1)
