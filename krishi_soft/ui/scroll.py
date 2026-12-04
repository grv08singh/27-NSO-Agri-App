"""FitScroll: holds a page; the page fills the area when there is room and keeps its own size, with scroll bars,
when there is not (small screen, large Windows scaling). One mouse-wheel handler for the whole window scrolls the
nearest scrollable area under the pointer (README §5.2, §8 F28)."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from krishi_soft.ui.scaling import px
from krishi_soft.ui.theme import P

SELF_SCROLLING = {"Treeview", "Text", "Listbox", "TCombobox"}     # scroll themselves (their class bindings)


def install_wheel(root: tk.Misc) -> None:
    """Mouse wheel (Shift + wheel: sideways) goes to the nearest widget under the pointer that has a
    `wheel_scroll(units, sideways) -> bool` method (FitScroll, ScrollFrame, TickGrid)."""
    if getattr(root, "_wheel_installed", False):
        return
    root._wheel_installed = True
    root.bind_all("<MouseWheel>", lambda e: _dispatch(root, e, False), add="+")
    root.bind_all("<Shift-MouseWheel>", lambda e: _dispatch(root, e, True), add="+")


def _dispatch(root: tk.Misc, e, sideways: bool) -> None:
    try:
        w = root.winfo_containing(e.x_root, e.y_root)
    except (KeyError, tk.TclError):                      # pointer over a combobox drop-down etc.
        return
    if w is None or w.winfo_class() in SELF_SCROLLING:
        return
    units = -1 if e.delta > 0 else 1
    while w is not None:
        f = getattr(w, "wheel_scroll", None)
        if f is not None and f(units, sideways):
            return
        w = w.master


class FitScroll(ttk.Frame):
    """`inner` is as large as the visible area, or larger (then scroll bars appear). horizontal=False: the width
    always follows the area (a sidebar)."""

    def __init__(self, master, horizontal: bool = True, style: str = "TFrame", background: str | None = None):
        super().__init__(master, style=style)
        self.horizontal = horizontal
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=background or P["bg"],
                                xscrollincrement=px(24), yscrollincrement=px(24))
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner = ttk.Frame(self.canvas, style=style)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self._last = None
        self.canvas.bind("<Configure>", lambda _e: self.fit())
        self.inner.bind("<Configure>", lambda _e: self.fit())
        self.after(300, self._watch)
        self._footer: ttk.Frame | None = None

    def footer_frame(self) -> ttk.Frame:
        """A bar under the scrolled area (not scrolled): what is put in it stays visible at the bottom whatever the
        window size and the Windows scaling (Module 5 'View Schedule'; F47)."""
        if self._footer is None:
            self._footer = ttk.Frame(self, style=self.cget("style") or "TFrame", padding=(px(16), px(6), px(16), px(8)))
            self._footer.grid(row=2, column=0, columnspan=2, sticky="ew")
        return self._footer

    def _watch(self) -> None:
        """The page's wanted size changes without an event (a table filled, a form drawn): check a few times a
        second while visible."""
        try:
            if self.winfo_ismapped():
                self.fit()
            self.after(300, self._watch)
        except tk.TclError:                              # destroyed
            pass

    def fit(self) -> None:
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        if cw <= 1 or ch <= 1:
            return
        rw, rh = self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()
        if not self.horizontal:                          # a sidebar: width follows its content, height scrolls
            self.canvas.configure(width=rw)
        w = max(cw, rw) if self.horizontal else cw
        h = max(ch, rh)
        state = (w, h, cw, ch)
        if state == self._last:
            return
        self._last = state
        self.canvas.itemconfigure(self._win, width=w, height=h)
        self.canvas.configure(scrollregion=(0, 0, w, h))
        if rh > ch:
            self.vbar.grid(row=0, column=1, sticky="ns")
        else:
            self.vbar.grid_remove()
            self.canvas.yview_moveto(0)
        if self.horizontal and rw > cw:
            self.hbar.grid(row=1, column=0, sticky="ew")
        else:
            self.hbar.grid_remove()
            self.canvas.xview_moveto(0)

    def wheel_scroll(self, units: int, sideways: bool) -> bool:
        bar = self.hbar if sideways else self.vbar
        if not bar.winfo_ismapped():
            return False
        (self.canvas.xview_scroll if sideways else self.canvas.yview_scroll)(units * 2, "units")
        return True

    def top(self) -> None:
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)
