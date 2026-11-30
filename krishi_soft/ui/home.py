"""Home page: farm banner, Year dropdown, 'Import Master List' tile (Module 1), 4 x 6 grid of state tiles."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.core import lookups, repo
from krishi_soft.core.paths import import_masterlist_dir, safe_name
from krishi_soft.modules.m01_master_list import service as m01
from krishi_soft.ui.components import card, open_folder, report_dialog, show_error, tile_button
from krishi_soft.ui.theme import FieldBanner
from krishi_soft.ui.scaling import px

ROWS, COLS = 4, 6


class HomeFrame(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        FieldBanner(self, "Krishi-Soft",
                    "Crop Cutting Experiments  ·  Master Lists  ·  Schedules  ·  Validation", height=170).pack(fill="x")

        body = ttk.Frame(self, padding=(px(24), px(18), px(24), px(12)))
        body.pack(fill="both", expand=True)

        top = ttk.Frame(body)
        top.pack(fill="x")
        year_card = card(top)
        year_card.pack(side="left", fill="y")
        ttk.Label(year_card, text="Agricultural year", style="CardTitle.TLabel").pack(anchor="w")
        self.year_box = ttk.Combobox(year_card, state="readonly", width=14, font=("Segoe UI", 12))
        self.year_box.pack(anchor="w", pady=(8, 4))
        self.year_box.bind("<<ComboboxSelected>>", lambda _e: self._year_changed())
        self.year_hint = ttk.Label(year_card, style="CardSub.TLabel")
        self.year_hint.pack(anchor="w")

        import_card = card(top)
        import_card.pack(side="left", fill="both", expand=True, padx=(px(16), 0))
        ttk.Label(import_card, text="Master List", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(import_card, style="CardSub.TLabel",
                  text="Place the state Master List workbooks (file name must contain the year, e.g. 2025-26) "
                       "in the input folder, then import.").pack(anchor="w", pady=(2, 10))
        row = ttk.Frame(import_card, style="CardInner.TFrame")
        row.pack(anchor="w")
        tile_button(row, "Import Master List", self._import).pack(side="left")
        ttk.Button(row, text="Open input folder",
                   command=lambda: open_folder(import_masterlist_dir(), create=True)).pack(
            side="left", padx=12)

        head = ttk.Frame(body)
        head.pack(fill="x", pady=(px(20), px(6)))
        ttk.Label(head, text="Select a State", style="Section.TLabel").pack(side="left")
        self.grid_hint = ttk.Label(head, style="Sub.TLabel")
        self.grid_hint.pack(side="left", padx=12)

        self.grid_frame = ttk.Frame(body)
        self.grid_frame.pack(fill="both", expand=True)
        for c in range(COLS):
            self.grid_frame.columnconfigure(c, weight=1, uniform="tile")
        for r in range(ROWS):
            self.grid_frame.rowconfigure(r, weight=1, uniform="tile")
        self.tiles: list[ttk.Button] = []
        for i in range(ROWS * COLS):
            b = ttk.Button(self.grid_frame, style="State.TButton", state="disabled")
            b.grid(row=i // COLS, column=i % COLS, sticky="nsew", padx=px(5), pady=px(5))
            self.tiles.append(b)
        self.refresh()

    def refresh(self) -> None:
        years = repo.masterlist_years()
        self.year_box.configure(values=years, state="readonly" if years else "disabled")
        if years:
            if self.app.ctx.year not in years:
                self.app.ctx.set(year=years[-1])
            self.year_box.set(self.app.ctx.year)
            self.year_hint.configure(text=f"{len(years)} year(s) available")
        else:
            self.year_box.set("")
            self.year_hint.configure(text="No Master List imported yet")
        self._refresh_tiles()

    def _year_changed(self) -> None:
        self.app.ctx.set(year=self.year_box.get())
        self._refresh_tiles()

    def _refresh_tiles(self) -> None:
        info = lookups.load_state_info().head(ROWS * COLS)
        with_data = set(repo.states_with_masterlist(self.app.ctx.year))
        names = list(info["STATENAME"])
        active = 0
        for i, b in enumerate(self.tiles):
            if i < len(names):
                name = names[i]
                ok = safe_name(name) in with_data
                active += ok
                b.configure(text=name, state="normal" if ok else "disabled",
                            command=lambda n=safe_name(name): self.app.open_workspace(n))
            else:
                b.configure(text="", state="disabled", command=None)
        year = self.app.ctx.year
        self.grid_hint.configure(text=f"{active} state(s) have a Master List for {year}" if year
                                 else "Import a Master List to activate the state tiles")

    def _import(self) -> None:
        def done(rep, err):
            if err:
                show_error("Import Master List failed", err)
                return
            self.refresh()
            report_dialog(self, rep, "Master List has errors")
        self.app.run_task("Importing Master Lists…", lambda progress: m01.import_master_lists(progress), done)
