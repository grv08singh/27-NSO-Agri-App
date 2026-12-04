"""Module 3 page: Season radio buttons (the Module 6.1 panel; first season selected on arrival) + tiles 'Control Register (CR)' (by RO) and 'Crop-Wise CR' (by crop) + Central
and State tables for the selected season; each tile also saves <Season Nm>_<Sample>_CR.csv /
<Season Nm>_<Sample>_CropWise_CR.csv for the selected season only.
On arrival nothing is shown — no Control Register saved earlier (owner, 2026-12-04, F47); a tile click builds it from
the latest schedules, and then choosing another season shows that season of the register built on the page."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.core import paths
from krishi_soft.modules.m03_control_register import service
from krishi_soft.ui.components import open_folder, show_error, tile_button
from krishi_soft.ui.selection_panel import SelectionPanel
from krishi_soft.ui.page_base import ModulePage
from krishi_soft.ui.table import DataFrameTable
from krishi_soft.ui.scaling import px

RO_VIEW, CROP_VIEW = "ro", "crop"


def _one_label(df, code: str, name: str, title: str):
    """Display only: code + name in one column ('0311 JOWAR_UI') so both side-by-side tables fit."""
    label = (df[code].astype(str) + " " + df[name].astype(str)).str.strip()
    return df.drop(columns=[code, name]).assign(**{title: label})[[title] + [c for c in df.columns
                                                                            if c not in (code, name)]]


class ControlRegisterPage(ModulePage):
    title = "Module 3 — Control Register"
    subtitle = ("Planned, Received, Harvested, Missed, Lost, Rejected and NR counts for the selected season — "
                "by Regional Office or by crop. Master List joined with Sch20RC7 on UID (saved as CR_RC7.csv).")

    def __init__(self, master, app):
        super().__init__(master, app)
        self.cr: service.ControlRegister | None = None
        self.view = RO_VIEW
        self.season_labels: dict[str, str] = {}         # SEASONCODE -> "1 · KHARIF"
        self.season_names: dict[str, str] = {}          # SEASONCODE -> "KHARIF" (names of the saved files)

        bar = ttk.Frame(self)
        bar.pack(anchor="w", fill="x")
        self.panel = SelectionPanel(bar, samples=None, crops=None, on_change=self._show)
        self.panel.pack(side="left", fill="y", padx=(0, 14))
        tile_button(bar, "Control Register (CR)", lambda: self._run(RO_VIEW)).pack(side="left")
        tile_button(bar, "Crop-Wise CR", lambda: self._run(CROP_VIEW)).pack(side="left", padx=(12, 0))
        self.open_btn = ttk.Button(bar, text="Open folder",                    # made when missing
                                   command=lambda: open_folder(paths.control_register_file(self.state, self.year).parent,
                                                               create=True))
        self.open_btn.pack(side="left", padx=12)
        self.saved_lbl = ttk.Label(self, style="Sub.TLabel", justify="left", wraplength=px(900))
        self.saved_lbl.pack(anchor="w", pady=(6, 0))

        panes = ttk.Panedwindow(self, orient="horizontal")    # Central left, State right; drag to resize
        panes.pack(fill="both", expand=True, pady=(12, 0))
        left, right = ttk.Frame(panes), ttk.Frame(panes)
        panes.add(left, weight=1)
        panes.add(right, weight=1)
        self._sash_moved = False                        # keep the divider centred until the user drags it
        panes.bind("<ButtonRelease-1>", lambda _e: setattr(self, "_sash_moved", True))
        panes.bind("<Configure>", lambda e: None if self._sash_moved else panes.sashpos(0, e.width // 2))
        self.central_lbl = ttk.Label(left, style="Section.TLabel")
        self.central_lbl.pack(anchor="w", pady=(4, 4))
        self.central = DataFrameTable(left, height=6, fit=True)
        self.central.pack(fill="both", expand=True, padx=(0, 8))
        self.state_lbl = ttk.Label(right, style="Section.TLabel")
        self.state_lbl.pack(anchor="w", padx=(8, 0), pady=(4, 4))
        self.state_tbl = DataFrameTable(right, height=6, fit=True)
        self.state_tbl.pack(fill="both", expand=True, padx=(8, 0))
        self.refresh()

    # ---------------------------------------------------------------- season list
    def refresh(self) -> None:
        """Year/State changed: reload the seasons of this state and clear the tables."""
        self.cr = None
        self.saved_lbl.configure(text="")
        self.central.clear()
        self.state_tbl.clear()
        seasons = service.seasons(self.state, self.year) if self.state and self.year else []
        self.season_labels = {code: f"{code} · {name}" if name else code for code, name in seasons}
        self.season_names = {code: name or code for code, name in seasons}
        self.panel.set_seasons(list(self.season_labels.items()))
        self.panel.select_first()
        self._show()

    def _season(self) -> str | None:
        return self.panel.season() or None

    def _set_captions(self) -> None:
        season = f"Season {self.season_labels.get(self.panel.season(), '—')}"
        by = "by Crop" if self.view == CROP_VIEW else "by Regional Office"
        self.central_lbl.configure(text=f"Central sample (ST = 1), {by}   —   {season}")
        state_by = "by Crop" if self.view == CROP_VIEW else "total"
        self.state_lbl.configure(text=f"State sample (ST = 2), {state_by}   —   {season}")

    # ---------------------------------------------------------------- actions
    def _show(self) -> None:
        """Show the selected season in the current view from the register built on this page (no rebuild); nothing
        before a tile is clicked — a register saved earlier is not shown (F47)."""
        season = self._season()
        tables = None
        if self.cr is not None:
            tables = dict(service.sample_tables(self.cr, self.view, season))
        else:
            self.saved_lbl.configure(text="Click Control Register (CR) or Crop-Wise CR to build it from the latest "
                                          "schedules." if season else "")
        self._set_captions()
        if tables is None:
            self.central.clear()
            self.state_tbl.clear()
            return
        central, state = tables["Central"], tables["State"]
        if self.view == CROP_VIEW:
            central = _one_label(central, "CROPCODE", "CROPNAME", "Crop")
            state = _one_label(state, "CROPCODE", "CROPNAME", "Crop")
        else:
            central = _one_label(central, "ROCODE", "RONAME", "Regional Office")
        self.central.set_df(central)
        self.state_tbl.set_df(state)

    def _run(self, view: str) -> None:
        if not self._season():
            show_error("Control Register", ValueError("No season found in the Master List of this state"))
            return
        self.view = view                         # a tile click always rebuilds (picks up newly imported schedules)
        state, year, season = self.state, self.year, self._season()

        def done(cr, err):
            if err:
                show_error("Control Register failed", err)
                return
            self.cr = cr
            self._show()
            self.saved_lbl.configure(text=f"Saved {len(cr.saved)} file(s): "
                                          + ", ".join(p.name for p in cr.saved))
        self.app.run_task("Generating Control Register…", lambda _p: service.generate(state, year, view, season), done)
