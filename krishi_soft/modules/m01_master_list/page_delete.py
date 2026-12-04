"""Home → Import Master List box → 'Delete Master List…': tick one or several states that have a Master List for the
year chosen on Home, then Delete (asked once more) — logic: service.delete_master_lists (owner, 2026-12-04, F47)."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from krishi_soft.core import repo
from krishi_soft.modules.m01_master_list import service
from krishi_soft.ui.components import card, show_error
from krishi_soft.ui.scaling import fit_geometry, px
from krishi_soft.ui.theme import P
from krishi_soft.ui.tickgrid import TickGrid


class DeleteMasterListDialog(tk.Toplevel):
    def __init__(self, owner: tk.Misc, year: str, on_deleted=None):
        root = owner.winfo_toplevel()
        super().__init__(root)
        self.year, self.on_deleted = year, on_deleted
        self.title(f"Delete Master List — {year}")
        self.configure(background=P["bg"])
        fit_geometry(self, 620, 420)
        self.transient(root)
        body = ttk.Frame(self, padding=px(16))
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Delete the Master List of {year} for", style="Section.TLabel").pack(anchor="w")
        states = repo.states_with_masterlist(year)
        bar = ttk.Frame(body)
        bar.pack(side="bottom", fill="x")
        self.delete_btn = ttk.Button(bar, text="Delete", style="Danger.TButton", state="disabled", command=self._delete)
        self.delete_btn.pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="left", padx=px(10))
        ttk.Label(body, style="Sub.TLabel", wraplength=px(560), justify="left",
                  text=f"Only the ML_{year}.csv files are deleted; schedules, estimates and reports stay."
                  if states else f"No state has a Master List for {year}.").pack(side="bottom", anchor="w",
                                                                                 pady=(0, px(8)))
        box = card(body)
        box.pack(fill="both", expand=True, pady=(px(8), px(10)))
        self.grid_ = TickGrid(box, columns=3, rows=8, bulk=True, on_change=self._ticked, min_width=480)
        self.grid_.pack(fill="both", expand=True)
        self.grid_.set_items([(s, s) for s in states])
        self.grab_set()

    def _ticked(self) -> None:
        n = len(self.grid_.selected())
        self.delete_btn.configure(state="normal" if n else "disabled",
                                  text=f"Delete {n} Master List(s)" if n else "Delete")

    def _delete(self) -> None:
        states = self.grid_.selected()
        if not states:
            return
        ok = messagebox.askyesno("Delete Master List",
                                 f"Delete the {self.year} Master List of {len(states)} state(s)?\n\n"
                                 + "\n".join(f"•  {s}" for s in states) + "\n\nThis cannot be undone.",
                                 icon="warning", parent=self)
        if not ok:
            return
        try:
            removed = service.delete_master_lists(states, self.year)
        except OSError as e:
            show_error("Delete Master List", e)
            return
        self.destroy()
        if self.on_deleted:
            self.on_deleted(removed)
