"""Main window: Home <-> State workspace (banner, Year/State toolbar, left pane from the module registry)."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from krishi_soft.core import repo
from krishi_soft.modules.registry import MODULES
from krishi_soft.modules.registry import spec as module_spec
from krishi_soft.ui.app_state import AppState
from krishi_soft.ui.home import HomeFrame
from krishi_soft.ui.theme import FieldBanner, app_icon, apply_theme
from krishi_soft.ui.worker import run_in_thread


class WorkspaceFrame(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.pages: dict[int, ttk.Frame] = {}
        self.current: int | None = None

        self.banner = FieldBanner(self, "Krishi-Soft", "State workspace", height=78, compact=True)
        self.banner.pack(fill="x")

        bar = ttk.Frame(self, style="Toolbar.TFrame", padding=(14, 8))
        bar.pack(fill="x")
        ttk.Button(bar, text="⟵  Home", style="Home.TButton", command=app.show_home).pack(side="left")
        ttk.Label(bar, text="Year", style="Toolbar.TLabel").pack(side="left", padx=(24, 6))
        self.year_box = ttk.Combobox(bar, state="readonly", width=10)
        self.year_box.pack(side="left")
        ttk.Label(bar, text="State", style="Toolbar.TLabel").pack(side="left", padx=(18, 6))
        self.state_box = ttk.Combobox(bar, state="readonly", width=26)
        self.state_box.pack(side="left")
        self.year_box.bind("<<ComboboxSelected>>", lambda _e: self._year_picked())
        self.state_box.bind("<<ComboboxSelected>>", lambda _e: app.ctx.set(state=self.state_box.get()))
        tk.Frame(self, height=2, background="#D9C27A").pack(fill="x")

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        nav = ttk.Frame(body, style="Sidebar.TFrame", padding=(0, 14))
        nav.pack(side="left", fill="y")
        ttk.Label(nav, text="   MODULES", style="SidebarHead.TLabel").pack(anchor="w", pady=(0, 8))
        self.nav_buttons = {}
        for spec in MODULES:
            sub = spec.parent is not None
            text = f"        {spec.key}  {spec.title}" if sub else f"  {spec.key}   {spec.title}"
            b = ttk.Button(nav, text=text, style="NavSub.TButton" if sub else "Nav.TButton", width=28,
                           command=lambda k=spec.key: self.show_module(k))
            b.pack(fill="x")
            self.nav_buttons[spec.key] = b
        self.content = ttk.Frame(body)
        self.content.pack(side="left", fill="both", expand=True)
        app.ctx.subscribe(self._context_changed)

    def sync_header(self) -> None:
        st = self.app.ctx
        self.year_box.configure(values=repo.masterlist_years())
        self.year_box.set(st.year)
        states = repo.states_with_masterlist(st.year)
        self.state_box.configure(values=states)
        self.state_box.set(st.state if st.state in states else "")
        self.banner.set_text(subtitle="Crop Cutting Experiments", right=f"{st.state}   ·   {st.year}" if st.ready else "")

    def _year_picked(self) -> None:
        year = self.year_box.get()
        states = repo.states_with_masterlist(year)
        state = self.app.ctx.state if self.app.ctx.state in states else (states[0] if states else "")
        self.app.ctx.set(year=year, state=state)

    def _context_changed(self) -> None:
        self.sync_header()
        for page in self.pages.values():
            page.refresh()

    def _nav_style(self, key: str, active: bool) -> None:
        s = module_spec(key)
        base = "NavSub" if s.parent else "Nav"
        self.nav_buttons[key].configure(style=f"{base}Active.TButton" if active else f"{base}.TButton")
        if s.parent:                                         # the heading shows which module is open
            self.nav_buttons[s.parent].configure(style="NavActive.TButton" if active else "Nav.TButton")

    def show_module(self, key) -> None:
        """Open a module page (key int or str: 3, "7", "7.2"); a heading opens its first sub-module."""
        spec = module_spec(key)
        if self.current is not None:
            self.pages[self.current].pack_forget()
            self._nav_style(self.current, False)
        if spec.key not in self.pages:
            self.pages[spec.key] = spec.page(self.content, self.app)
        page = self.pages[spec.key]
        page.pack(fill="both", expand=True)
        self._nav_style(spec.key, True)
        self.current = spec.key
        if hasattr(page, "on_show"):
            page.on_show()


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Krishi-Soft — Crop Cutting Experiments")
        self.geometry("1320x840")
        self.minsize(1080, 700)
        try:
            self.state("zoomed")            # open maximised (Windows); wide tables get the full screen
        except tk.TclError:
            pass
        apply_theme(self)
        app_icon(self)
        self.ctx = AppState()

        status = ttk.Frame(self, style="Status.TFrame", padding=(12, 4))
        status.pack(fill="x", side="bottom")
        self.status_label = ttk.Label(status, text="Ready", style="Status.TLabel")
        self.status_label.pack(side="left")
        self.progress = ttk.Progressbar(status, length=240, mode="indeterminate")

        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)
        self.home = HomeFrame(container, self)
        self.workspace = WorkspaceFrame(container, self)
        for f in (self.home, self.workspace):
            f.grid(row=0, column=0, sticky="nsew")
        self.busy = False
        self.show_home()

    # ---------------------------------------------------------------- navigation
    def show_home(self) -> None:
        self.home.refresh()
        self.home.tkraise()

    def open_workspace(self, state: str) -> None:
        self.ctx.set(state=state)
        self.workspace.sync_header()
        if self.workspace.current is None:
            self.workspace.show_module(MODULES[0].key)
        self.workspace.tkraise()

    def refresh_context(self) -> None:
        """After an import: year/state lists may have changed."""
        self.workspace.sync_header()

    # ---------------------------------------------------------------- background tasks
    def run_task(self, text: str, job, on_done) -> None:
        if self.busy:
            self.status_label.configure(text="Please wait — another task is running")
            return
        self.busy = True
        self.status_label.configure(text=text)
        self.progress.pack(side="right")
        self.progress.start(12)
        self.configure(cursor="watch")

        def progress(i, n, item):
            self.status_label.configure(text=f"{text} {i}/{n}: {item}")

        def done(result, err):
            self.busy = False
            self.progress.stop()
            self.progress.pack_forget()
            self.configure(cursor="")
            self.status_label.configure(text="Ready" if err is None else f"Failed: {err}")
            on_done(result, err)
        run_in_thread(self, job, done, progress)
