"""Reusable widgets: styles, tile buttons, report view, folder opening."""
from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import pandas as pd

from krishi_soft.core.report import RunReport
from krishi_soft.ui.table import DataFrameTable
from krishi_soft.ui.theme import P, draw_leaf
from krishi_soft.ui.scaling import fit_geometry, pad, px


def tile_button(master, text: str, command, small: bool = False) -> ttk.Button:
    return ttk.Button(master, text=text, command=command, style="Small.Tile.TButton" if small else "Tile.TButton")


def page_header(master, title: str, subtitle: str = "") -> ttk.Frame:
    """Leaf mark + title, a short harvest-gold rule, muted subtitle."""
    f = ttk.Frame(master)
    row = ttk.Frame(f)
    row.pack(anchor="w")
    mark = tk.Canvas(row, width=px(34), height=px(34), highlightthickness=0, background=P["bg"])
    draw_leaf(mark, px(17), px(18), px(13), angle=-50)
    mark.pack(side="left", padx=(0, px(8)))
    ttk.Label(row, text=title, style="Title.TLabel").pack(side="left")
    tk.Frame(f, height=px(3), width=px(90), background=P["accent"]).pack(anchor="w", pady=(px(4), px(6)))
    if subtitle:
        sub = ttk.Label(f, text=subtitle, style="Sub.TLabel", wraplength=px(900), justify="left")
        sub.pack(anchor="w", fill="x")
        f.bind("<Configure>", lambda e: sub.configure(wraplength=max(px(300), min(px(1100), visible_width(f, e.width)
                                                                                  - px(10)))))
    return f


def visible_width(w: tk.Misc, width: int) -> int:
    """width, but no wider than the scrolling area (ui/scroll.FitScroll) the widget sits in: text wraps to what
    can be seen."""
    m = w.master
    while m is not None:
        canvas = getattr(m, "canvas", None)
        if canvas is not None and hasattr(m, "inner"):
            return min(width, max(1, canvas.winfo_width() - (w.winfo_rootx() - canvas.winfo_rootx())))
        m = m.master
    return width


def card(master, padding=14) -> ttk.Frame:
    """A white panel with a straw-coloured border."""
    return ttk.Frame(master, style="Card.TFrame", padding=pad(padding))


def open_folder(path: Path, create: bool = False) -> None:
    """Open a folder in Explorer; with create=True a missing folder is made first (the input folders)."""
    path = Path(path)
    if not path.exists():
        if not create:
            messagebox.showwarning("Folder not found", f"{path}\ndoes not exist yet.")
            return
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            messagebox.showerror("Folder not created", f"{path}\ncould not be created: {e}")
            return
    os.startfile(path)          # Windows


def open_file(path: Path) -> None:
    """Open a saved file in its program (an .xlsx in Excel)."""
    path = Path(path)
    if not path.exists():
        messagebox.showwarning("File not found", f"{path}\ndoes not exist yet.")
        return
    os.startfile(path)          # Windows


def show_error(title: str, err: BaseException) -> None:
    messagebox.showerror(title, f"{type(err).__name__}: {err}")


class ReportView(ttk.Frame):
    """Shows a RunReport: a red error banner + issues table (if any), then the summary tables."""

    def __init__(self, master, error_title: str = "There are errors"):
        super().__init__(master)
        self.error_title = error_title
        self.banner = ttk.Label(self, style="ErrorBanner.TLabel")
        self.messages = ttk.Label(self, style="Sub.TLabel", justify="left")
        self.tabs = ttk.Notebook(self)

    def show(self, rep: RunReport) -> None:
        for w in (self.banner, self.messages, self.tabs):
            w.pack_forget()
        for t in self.tabs.tabs():
            self.tabs.forget(t)
        n_err = sum(i["LEVEL"] == "ERROR" for i in rep.issues)
        n_warn = len(rep.issues) - n_err
        if n_err:
            self.banner.configure(text=f"⚠ {self.error_title} — {n_err} error(s), {n_warn} warning(s)",
                                  style="ErrorBanner.TLabel")
        else:
            self.banner.configure(text=f"✔ {rep.title} finished" + (f" — {n_warn} warning(s)" if n_warn else ""),
                                  style="OkBanner.TLabel")
        self.banner.pack(fill="x", pady=(4, 6))
        lines = list(rep.messages) + ([f"Issues saved to {rep.saved_to}"] if rep.saved_to else [])
        if lines:
            self.messages.configure(text="\n".join(lines))
            self.messages.pack(anchor="w")
        if rep.issues:
            self._add_tab("Errors & warnings", rep.issues_frame())
        for caption, df in rep.summary.items():
            self._add_tab(caption, df)
        self.tabs.pack(fill="both", expand=True, pady=4)
        if rep.issues:
            self.tabs.select(0)

    def _add_tab(self, caption: str, df: pd.DataFrame) -> None:
        t = DataFrameTable(self.tabs, height=12)
        t.set_df(df)
        self.tabs.add(t, text=caption)


def report_dialog(root: tk.Misc, rep: RunReport, error_title: str) -> None:
    win = tk.Toplevel(root)
    win.title(rep.title)
    fit_geometry(win, 1150, 640)
    win.configure(background=P["bg"])
    ttk.Button(win, text="Close", style="Home.TButton", width=14, command=win.destroy).pack(
        side="bottom", pady=(4, 14))                       # packed first so it is never squeezed out
    page_header(win, rep.title).pack(anchor="w", padx=16, pady=(14, 0))
    v = ReportView(win, error_title)
    v.pack(fill="both", expand=True, padx=16, pady=(0, 4))
    v.show(rep)
    win.transient(root)
    win.grab_set()
