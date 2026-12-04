"""The Season | Sample | Crop selection panel of Module 6.1, shared by Modules 3, 4, 6 and 7 (README §8 F31, F32): cards
side by side. Season: radio buttons (one). Sample: radio buttons (one), tick boxes (several) or no card. Crop: tick
boxes (several; 'Select All' / 'Clear All' above them unless bulk=False), radio buttons (one) or no card.
Nothing is selected until the page calls select_first() (first season, and first sample when asked) or the user picks.

The page supplies the items (set_seasons / set_samples / set_crops) and reacts through on_season (load the season's
samples and crops) and on_change (any choice)."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.ui.components import card
from krishi_soft.ui.tickgrid import TickGrid

ONE, MANY = "one", "many"


class SelectionPanel(ttk.Frame):
    def __init__(self, master, samples: str | None = ONE, crops: str | None = MANY, crop_title: str = "Crop(s)",
                 crop_columns: int = 3, crop_rows: int = 3, on_season=None, on_change=None, bulk: bool = True,
                 season_rows: int = 3):
        super().__init__(master)
        self.on_season, self.on_change = on_season, on_change
        self.season_grid = self._card("Season", TickGrid, columns=1, rows=season_rows, single=True, min_width=90,
                                      on_change=self._season_changed, last=not samples and not crops)
        self.sample_grid = None
        if samples:
            self.sample_grid = self._card("Sample", TickGrid, columns=1, rows=2, single=samples == ONE, min_width=90,
                                          on_change=self._changed, last=not crops)
        self.crop_grid = None
        if crops:
            self.crop_grid = self._card(crop_title, TickGrid, columns=crop_columns, rows=crop_rows,
                                        single=crops == ONE, bulk=bulk and crops == MANY, on_change=self._changed,
                                        last=True)

    def _card(self, title: str, cls, last: bool = False, **kw) -> TickGrid:
        box = card(self, padding=12)
        box.pack(side="left", fill="y", padx=(0, 0 if last else 10))
        ttk.Label(box, text=title, style="CardTitle.TLabel").pack(anchor="w")
        grid = cls(box, **kw)
        grid.pack(anchor="w", pady=(4, 0))
        return grid

    # ---------------------------------------------------------------- items (nothing selected)
    def set_seasons(self, items: list[tuple[str, str]]) -> None:
        self.season_grid.set_items(items)
        self.set_samples([])
        self.set_crops([])

    def set_samples(self, items: list[tuple[str, str]]) -> None:
        if self.sample_grid is not None:
            self.sample_grid.set_items(items)

    def set_crops(self, items: list[tuple[str, str]]) -> None:
        if self.crop_grid is not None:
            self.crop_grid.set_items(items)

    def select_first(self, sample: bool = False) -> None:
        """On arrival: the first season (its samples / crops loaded) and, with sample=True, the first sample."""
        if self.season_grid.visible:
            self.select_season(self.season_grid.visible[0])
        if sample and self.sample_grid is not None and self.sample_grid.visible:
            self.sample_grid.select([self.sample_grid.visible[0]])

    # ---------------------------------------------------------------- values
    def season(self) -> str:
        s = self.season_grid.selected()
        return s[0] if s else ""

    def samples(self) -> list[str]:
        return self.sample_grid.selected() if self.sample_grid is not None else []

    def sample(self) -> str:
        s = self.samples()
        return s[0] if s else ""

    def crops(self) -> list[str]:
        return self.crop_grid.selected() if self.crop_grid is not None else []

    def crop(self) -> str:
        c = self.crops()
        return c[0] if c else ""

    def select_season(self, code: str) -> None:
        """Choose a season by code and load its samples / crops (no on_change)."""
        if code != self.season() and code in self.season_grid.buttons:
            self.season_grid.select([code])
            if self.on_season:
                self.on_season()

    def select_samples(self, values) -> None:
        if self.sample_grid is not None:
            self.sample_grid.select(values)

    def select_crops(self, values) -> None:
        if self.crop_grid is not None:
            self.crop_grid.select(values)

    # ---------------------------------------------------------------- events
    def _season_changed(self) -> None:
        if self.on_season:
            self.on_season()
        self._changed()

    def _changed(self) -> None:
        if self.on_change:
            self.on_change()
