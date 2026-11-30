"""Base class of every module page."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.ui.components import page_header
from krishi_soft.ui.scaling import px


class ModulePage(ttk.Frame):
    """A module's home page. `app` is the MainWindow (app.ctx = Year/State, app.run_task)."""

    title = ""
    subtitle = ""

    def __init__(self, master, app):
        super().__init__(master, padding=px(16))
        self.app = app
        page_header(self, self.title, self.subtitle).pack(anchor="w", fill="x", pady=(0, px(12)))

    @property
    def state(self) -> str:
        return self.app.ctx.state

    @property
    def year(self) -> str:
        return self.app.ctx.year

    def refresh(self) -> None:
        """Called when Year or State changes while this page exists."""
