"""TickGrid: tick boxes (or, with single=True, radio buttons: one choice) in a grid of columns, a few rows visible,
scrolling when there are more; items can be hidden (show_only) and the boxes locked (set_enabled). bulk=True adds
'Select All' and 'Clear All' tick boxes above the items. Used by Modules 4, 6 and 7 (ui/selection_panel).
set_locked(values): those items are done already (F47) — greyed, marked DONE_MARK, cannot be ticked; one that is ticked
stays clickable until it is unticked, Select All skips them."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from krishi_soft.ui.scaling import px
from krishi_soft.ui.theme import P

DONE_MARK = "  ✓ done"


class TickGrid(ttk.Frame):
    """Tick boxes in a grid of `columns`, `rows` rows visible, scrolling vertically when there are more."""

    def __init__(self, master, columns: int, rows: int, on_change=None, single: bool = False, bulk: bool = False,
                 min_width: int = 200):
        super().__init__(master, style="CardInner.TFrame")
        self.columns, self.rows, self.on_change, self.single = columns, rows, on_change, single
        self.min_width = min_width
        self.all_var, self.none_var = tk.BooleanVar(value=False), tk.BooleanVar(value=True)
        self.bulk_buttons: list[ttk.Checkbutton] = []
        if bulk and not single:
            head = ttk.Frame(self, style="CardInner.TFrame")
            head.pack(side="top", anchor="w", pady=(0, px(4)))
            for text, var, cmd in (("Select All", self.all_var, self._select_all_clicked),
                                   ("Clear All", self.none_var, self._clear_all_clicked)):
                b = ttk.Checkbutton(head, text=text, variable=var, style="Card.TCheckbutton", command=cmd)
                b.pack(side="left", padx=(0, px(18)))
                self.bulk_buttons.append(b)
            ttk.Separator(self, orient="horizontal").pack(side="top", fill="x", pady=(0, px(4)))
        body = ttk.Frame(self, style="CardInner.TFrame")
        body.pack(side="top", fill="both", expand=True)
        self.canvas = tk.Canvas(body, highlightthickness=0, background=P["surface"], borderwidth=0)
        self.bar = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.inner = ttk.Frame(self.canvas, style="CardInner.TFrame")
        self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda _e: self._fit())
        self.choice = tk.StringVar(value="")                  # single: the chosen value ("" = none)
        self.vars: dict[str, tk.BooleanVar] = {}              # tick boxes (single: unused, kept empty)
        self.buttons: dict[str, ttk.Widget] = {}
        self.texts: dict[str, str] = {}
        self.visible: list[str] = []
        self.locked: set[str] = set()
        self.enabled = True

    def set_items(self, items: list[tuple[str, str]], selected: bool = False) -> None:
        """items: (value, text). selected: tick them all (tick boxes only)."""
        for w in self.inner.winfo_children():
            w.destroy()
        self.vars, self.buttons, self.texts, self.locked = {}, {}, {}, set()
        self.choice.set("")
        for value, text in items:
            if self.single:
                b = ttk.Radiobutton(self.inner, text=text, value=value, variable=self.choice,
                                    style="Card.TRadiobutton", command=self._changed)
            else:
                v = tk.BooleanVar(value=selected)
                b = ttk.Checkbutton(self.inner, text=text, variable=v, style="Card.TCheckbutton",
                                    command=self._changed)
                self.vars[value] = v
            self.buttons[value] = b
            self.texts[value] = text
        self.show_only(None)
        self._apply_states()

    def show_only(self, values=None) -> None:
        """Show the items in `values` (None: all), in their order; hidden items are unticked."""
        keep = None if values is None else set(values)
        for w in self.buttons.values():
            w.grid_remove()
        self.visible = []
        for value, b in self.buttons.items():
            if keep is not None and value not in keep:
                self._untick(value)
                continue
            k = len(self.visible)
            b.grid(row=k // self.columns, column=k % self.columns, sticky="w", padx=(0, px(10)))
            self.visible.append(value)
        self.canvas.yview_moveto(0)
        self._sync_bulk()
        self._fit()

    def _untick(self, value: str) -> None:
        if self.single:
            if self.choice.get() == value:
                self.choice.set("")
        else:
            self.vars[value].set(False)

    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        for b in self.bulk_buttons:
            b.configure(state="normal" if on else "disabled")
        self._apply_states()

    def set_locked(self, values) -> None:
        """Mark items as done (F47): greyed with DONE_MARK, not tickable; a ticked one stays enabled until unticked."""
        self.locked = {v for v in values if v in self.buttons}
        for v, b in self.buttons.items():
            b.configure(text=self.texts[v] + (DONE_MARK if v in self.locked else ""))
        self._apply_states()

    def _apply_states(self) -> None:
        ticked = set(self.selected())
        for v, b in self.buttons.items():
            on = self.enabled and (v not in self.locked or v in ticked)
            b.configure(state="normal" if on else "disabled")

    def _fit(self) -> None:
        self.inner.update_idletasks()
        w, h = self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()
        kids = [k for k in self.inner.winfo_children() if k.winfo_manager()]
        row_h = kids[0].winfo_reqheight() if kids else px(24)
        self.canvas.configure(width=max(w, px(self.min_width)), height=row_h * self.rows, scrollregion=(0, 0, w, h))
        if h > row_h * self.rows + 2:
            self.bar.pack(side="left", fill="y")
        else:
            self.bar.pack_forget()

    def wheel_scroll(self, units: int, sideways: bool) -> bool:
        """Mouse wheel over the boxes (ui/scroll.install_wheel): scroll them when they do not all fit."""
        if sideways or not self.bar.winfo_ismapped():
            return False
        self.canvas.yview_scroll(units, "units")
        return True

    # ---------------------------------------------------------------- Select All / Clear All
    def _sync_bulk(self) -> None:
        """'Select All' is ticked while every shown item is ticked, 'Clear All' while none is."""
        ticked = self.selected()
        free = [v for v in self.visible if v in self.vars and v not in self.locked]
        self.all_var.set(bool(free) and all(self.vars[v].get() for v in free))
        self.none_var.set(not ticked)

    def _select_all_clicked(self) -> None:
        on = self.all_var.get()                        # ticked -> tick every shown item; unticked -> clear
        for v in self.visible:
            self.vars[v].set(on and v not in self.locked)
        self._changed()

    def _clear_all_clicked(self) -> None:
        for v in self.vars.values():
            v.set(False)
        self._changed()

    def _changed(self) -> None:
        self._sync_bulk()
        self._apply_states()
        if self.on_change:
            self.on_change()

    # ---------------------------------------------------------------- values
    def selected(self) -> list[str]:
        if self.single:
            c = self.choice.get()
            return [c] if c in self.buttons else []
        return [k for k, v in self.vars.items() if v.get()]

    def select(self, values) -> None:
        """Tick these items (locked ones are skipped)."""
        values = [v for v in values if v not in self.locked]
        if self.single:
            self.choice.set(next((v for v in values if v in self.buttons), ""))
        else:
            for k, v in self.vars.items():
                v.set(k in set(values))
        self._sync_bulk()
        self._apply_states()

    def locked_selected(self) -> list[str]:
        """Ticked items that are done (they cannot be run again)."""
        return [v for v in self.selected() if v in self.locked]
