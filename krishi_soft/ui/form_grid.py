"""Form-style tables like the Access forms: a grid of boxed cells — headings, read-only values and data-entry
cells that are always editable (white box; one click puts the cursor in it). Plus ScrollFrame, a vertically
scrolling container for pages taller than the window."""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable

from krishi_soft.core.cells import Cell, style_of
from krishi_soft.ui.theme import FONT, P

ENTRY_BG = "#FFFFFF"
VALUE_BG = "#F4F1E4"                 # read-only value: light straw (Access shows calculated boxes greyed)
HEAD_BG = "#DCE6D3"                  # column heading / row label
TITLE_BG = "#C9DCC0"                 # section title bar


class GridTable(tk.Frame):
    """build(rows) draws rows of Cell; editable cells are tk.Entry boxes (always enabled).
    on_edit(key) fires on every key stroke, on_commit(key) when the cell is left (Tab, Return, click elsewhere)."""

    def __init__(self, master, on_edit: Callable[[str], None] | None = None,
                 on_commit: Callable[[str], None] | None = None, size: int = 10, max_width: int = 22):
        super().__init__(master, background=P["border"], padx=1, pady=1)
        self.on_edit, self.on_commit = on_edit, on_commit
        self.size, self.max_width = size, max_width
        self.widgets: dict[str, tk.Widget] = {}
        self.vars: dict[str, tk.StringVar] = {}
        self.row_widgets: dict[int, list[tk.Widget]] = {}
        self._font = tkfont.Font(family=FONT, size=size)
        self._bold = tkfont.Font(family=FONT, size=size, weight="bold")

    # ---------------------------------------------------------------- build
    def build(self, rows: list[list[Cell]], widths: list[int] | None = None) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.widgets, self.vars, self.row_widgets = {}, {}, {}
        widths = widths or self._widths(rows)
        for r, row in enumerate(rows):
            c = 0
            for cell in row:
                w = sum(widths[c:c + cell.span]) + 2 * (cell.span - 1)
                widget = self._cell(cell, w)
                self.row_widgets.setdefault(r, []).append(widget)
                widget.grid(row=r, column=c, columnspan=cell.span, sticky="nsew", padx=(0, 1), pady=(0, 1))
                if cell.key:
                    self.widgets[cell.key] = widget
                c += cell.span

    def _widths(self, rows) -> list[int]:
        n = max((sum(c.span for c in row) for row in rows), default=0)
        out = [3] * n
        for row in rows:
            c = 0
            for cell in row:
                if cell.span == 1 and cell.kind != "title":
                    longest = max((len(p) for p in str(cell.text).split("\n")), default=0)
                    cap, extra = ((self.max_width, 3) if cell.kind == "head" else
                                  (max(self.max_width, 34), 2) if cell.kind == "label" else
                                  (max(self.max_width, 24), 2))
                    out[c] = max(out[c], min(cap, longest + extra), 9 if cell.edit else 3)
                c += cell.span
        return out

    def _cell(self, cell: Cell, width: int) -> tk.Widget:
        if cell.edit:
            var = tk.StringVar(value=cell.text)
            e = tk.Entry(self, textvariable=var, width=width, font=self._font, justify=cell.anchor if cell.anchor != "w" else "left",
                         background=ENTRY_BG, relief="flat", borderwidth=0, highlightthickness=1,
                         highlightbackground=ENTRY_BG, highlightcolor=P["primary"], insertbackground=P["text"])
            e.bind("<KeyRelease>", lambda _e, k=cell.key: self.on_edit and self.on_edit(k))
            for ev in ("<FocusOut>", "<Return>"):
                e.bind(ev, lambda _e, k=cell.key: self.on_commit and self.on_commit(k))
            self.vars[cell.key] = var
            return e
        bg, fg, font = {"head": (HEAD_BG, P["primary_dark"], self._bold),
                        "label": (HEAD_BG, P["primary_dark"], self._font),
                        "title": (TITLE_BG, P["primary_dark"], self._bold)}.get(cell.kind, (VALUE_BG, P["text"], self._font))
        px = max(40, width * self._font.measure("0"))
        return tk.Label(self, text=cell.text, width=width, background=bg, foreground=fg, font=font,
                        anchor="center" if cell.kind == "title" else cell.anchor, justify="center",
                        wraplength=px, padx=3, pady=2)

    def tint_row(self, r: int, background: str, foreground: str | None = None) -> None:
        """Colour every cell of row r (0 = the first row given to build), e.g. a district to look at in red."""
        for w in self.row_widgets.get(r, []):
            w.configure(background=background)
            if isinstance(w, tk.Entry):
                w.configure(highlightbackground=background)
            if foreground:
                w.configure(foreground=foreground)

    # ---------------------------------------------------------------- values
    def get(self, key: str) -> str:
        if key in self.vars:
            return self.vars[key].get().strip()
        w = self.widgets.get(key)
        if w is None:
            return ""
        return w.label_text if hasattr(w, "label_text") else w.cget("text")

    def set(self, key: str, text) -> None:
        text = "" if text is None else str(text)
        if key in self.vars:
            if self.vars[key].get() != text:
                self.vars[key].set(text)
        elif key in self.widgets and self.widgets[key].cget("text") != text:
            self.widgets[key].configure(text=text)

    def values(self) -> dict[str, str]:
        """Every data-entry cell: key -> text."""
        return {k: v.get().strip() for k, v in self.vars.items()}


class ScrollFrame(ttk.Frame):
    """A frame whose `inner` scrolls vertically (mouse wheel while the pointer is over it)."""

    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=P["bg"])
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.xbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.bar.set, xscrollcommand=self.xbar.set)
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.bar.grid(row=0, column=1, sticky="ns")
        self.xbar.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            self._win, width=max(e.width, self.inner.winfo_reqwidth())))
    def wheel_scroll(self, units: int, sideways: bool) -> bool:
        """Mouse wheel over the sheet (ui/scroll.install_wheel); Shift + wheel scrolls sideways."""
        if sideways:
            if self.inner.winfo_reqwidth() <= self.canvas.winfo_width():
                return False
            self.canvas.xview_scroll(units, "units")
            return True
        if self.inner.winfo_reqheight() <= self.canvas.winfo_height():
            return False
        self.canvas.yview_scroll(units, "units")
        return True

    def top(self) -> None:
        self.canvas.yview_moveto(0)


FORM_LINE = "#7F7F7F"


class FormSheet(GridTable):
    """Draws a core.cells.Form: every box at its place on the form's grid (column widths, row heights, hidden rows
    of the form), styled as on the printed form (core.cells.style_of). Entry boxes are always editable (green, as
    on the form); get / set / values as GridTable."""

    def __init__(self, master, on_edit=None, on_commit=None):
        super().__init__(master, on_edit=on_edit, on_commit=on_commit)
        self.configure(background="#FFFFFF", padx=12, pady=12)
        self._fonts: dict[tuple, tkfont.Font] = {}
        self._used_rows = self._used_cols = 0

    def _font_for(self, size: int, bold: bool, underline: bool, family: str | None = None,
                  italic: bool = False) -> tkfont.Font:
        family = family or FONT
        key = (family, size, bold, underline, italic)
        if key not in self._fonts:
            self._fonts[key] = tkfont.Font(family=family, size=max(5, round(size)), weight="bold" if bold else "normal",
                                           underline=underline, slant="italic" if italic else "roman")
        return self._fonts[key]

    def build_form(self, form) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.widgets, self.vars = {}, {}
        for c in range(self._used_cols):                         # forget an earlier grid
            self.columnconfigure(c, minsize=0)
        for r in range(self._used_rows):
            self.rowconfigure(r, minsize=0)
        self._used_rows = self._used_cols = 0
        if form is None:
            return
        self._form = form
        base = self._font_for(form.font_size, False, False, form.font_name)
        zero, point = base.measure("0"), self.winfo_fpixels("1p")
        col_px = [round(form.width(c) * zero) + 4 for c in range(form.cols)]
        for c, px in enumerate(col_px):
            self.columnconfigure(c, minsize=px)
        for r in range(form.rows):
            self.rowconfigure(r, minsize=0 if r in form.hidden_rows else round(form.height(r) * point))
        self._used_rows, self._used_cols = form.rows, form.cols
        for p in form.boxes:
            rows = [r for r in range(p.row, p.row + p.rows) if r not in form.hidden_rows]
            if not rows:
                continue
            px = sum(col_px[p.col:p.col + p.cell.span])
            widget = self._form_cell(p.cell, form.font_size, px)
            widget.grid(row=rows[0], column=p.col, rowspan=len(rows), columnspan=p.cell.span, sticky="nsew")
            if p.cell.key:
                self.widgets[p.cell.key] = widget

    def _form_cell(self, cell: Cell, size: int, px: int) -> tk.Widget:
        st = style_of(cell)
        form = self._form
        font = self._font_for(size + st["size"], st["bold"], st["underline"], st["font"] or form.font_name,
                              st["italic"])
        bg = "#" + st["fill"] if st["fill"] else "#FFFFFF"
        fg = "#" + st["fg"] if st["fg"] else "#000000"
        justify = {"w": "left", "e": "right"}.get(cell.anchor, "center")
        valign = st["valign"] or form.valign
        anchor = {("top", "w"): "nw", ("top", "e"): "ne", ("top", "center"): "n",
                  ("bottom", "w"): "sw", ("bottom", "e"): "se", ("bottom", "center"): "s"}.get(
            (valign, cell.anchor), cell.anchor)
        wrap_on = form.wrap if st["wrap"] is None else st["wrap"]
        wrap = max(20, px - 8) if wrap_on else 0
        thick = 2 if st["weight"] == "medium" else 1
        if cell.edit:
            var = tk.StringVar(value=cell.text)
            e = tk.Entry(self, textvariable=var, width=1, font=font, justify=justify, background=bg, relief="flat",
                         borderwidth=0, highlightthickness=1, highlightbackground=FORM_LINE,
                         highlightcolor=P["primary"], insertbackground=P["text"], foreground=fg)
            e.bind("<KeyRelease>", lambda _e, k=cell.key: self.on_edit and self.on_edit(k))
            for ev in ("<FocusOut>", "<Return>"):
                e.bind(ev, lambda _e, k=cell.key: self.on_commit and self.on_commit(k))
            self.vars[cell.key] = var
            return e
        if st["border"] == "sides":                              # each side's own line (a box from an Excel sheet)
            w = {"thin": 1, "medium": 2, "thick": 3}
            sides = st["sides"] or {}
            l, r, t_, b = (w.get(sides.get(k), 0) for k in ("l", "r", "t", "b"))
            holder = tk.Frame(self, background="#000000" if sides else bg, highlightthickness=0, borderwidth=0)
            tk.Label(holder, text=cell.text, background=bg, foreground=fg, font=font, anchor=anchor, justify=justify,
                     wraplength=wrap, padx=2, pady=0, borderwidth=0).place(
                x=l, y=t_, relwidth=1, relheight=1, width=-(l + r), height=-(t_ + b))
            holder.label_text = cell.text
            return holder
        if st["border"] in ("bottom", "top", "tb"):              # a line under / over the text (fraction, rule)
            holder = tk.Frame(self, background=bg)
            for side in (("top", "bottom") if st["border"] == "tb" else (st["border"],)):
                tk.Frame(holder, background="#000000", height=thick).pack(side=side, fill="x")
            tk.Label(holder, text=cell.text, background=bg, foreground=fg, font=font, anchor=anchor,
                     justify=justify, wraplength=wrap, padx=3, pady=0).pack(fill="both", expand=True)
            holder.label_text = cell.text
            return holder
        return tk.Label(self, text=cell.text, width=1, background=bg, foreground=fg, font=font,
                        anchor=anchor, justify=justify, wraplength=wrap, padx=3, pady=1,
                        borderwidth=0, highlightthickness=1 if st["border"] == "box" else 0,
                        highlightbackground=FORM_LINE, highlightcolor=FORM_LINE)
