"""Base class of every module page."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.ui.components import page_header
from krishi_soft.ui.scaling import px


class ModulePage(ttk.Frame):
    """A module's home page. `app` is the MainWindow (app.ctx = Year/State, app.run_task)."""

    title = ""
    subtitle = ""          # what the page does — documentation only, not shown (owner, 2026-12-04, F47)

    def __init__(self, master, app):
        super().__init__(master, padding=px(16))
        self.app = app
        page_header(self, self.title).pack(anchor="w", fill="x", pady=(0, px(12)))

    def footer(self) -> ttk.Frame:
        """A bar fixed at the bottom of the page's scrolling holder (ui/scroll.FitScroll.footer_frame): always
        visible; without such a holder, a bar packed at the bottom of the page."""
        m = self.master
        while m is not None and not hasattr(m, "footer_frame"):
            m = m.master
        if m is not None:
            return m.footer_frame()
        f = ttk.Frame(self)
        f.pack(side="bottom", fill="x")
        return f

    @property
    def state(self) -> str:
        return self.app.ctx.state

    @property
    def year(self) -> str:
        return self.app.ctx.year

    def refresh(self) -> None:
        """Called when Year or State changes while this page exists."""
