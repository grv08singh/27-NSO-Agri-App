"""Home page: farm banner, Year dropdown, the Module 1 boxes (Import Master List with Delete Master List, Edit
Districts, Edit Crops — the two editors open in their own window), two count cards ("x/y states with ML",
"z experiments"; F47), 4 x 6 grid of state tiles.

The tile grid takes TILE_AREA (70 %) of the width and height left for it, at its top left; a long state name wraps inside its
tile and the tiles' font is the largest that fits every name (fit_tile_font), so it follows the Windows scaling, the
screen resolution and the window size."""
from __future__ import annotations

from tkinter import font as tkfont
from tkinter import messagebox, ttk

from krishi_soft.core import lookups, repo
from krishi_soft.core.paths import import_masterlist_dir, safe_name
from krishi_soft.modules.m01_master_list import service as m01
from krishi_soft.modules.m01_master_list.page_delete import DeleteMasterListDialog
from krishi_soft.modules.m01_master_list.page_edit import CropsPage, DistrictsPage, open_editor
from krishi_soft.ui.components import card, open_folder, report_dialog, show_error, tile_button
from krishi_soft.ui.theme import FONT, FieldBanner
from krishi_soft.ui.scaling import px

ROWS, COLS = 4, 6
TILE_AREA = 0.7                      # share of the free width and height the state tiles take (README §5.1)
TILE_GAP = 5                         # design px between tiles
FONT_SIZES = range(16, 6, -1)        # points tried, largest first


def wrap_lines(text: str, font: tkfont.Font, width: int) -> list[str] | None:
    """Words of text greedily wrapped to width pixels; None when one word alone is wider."""
    lines: list[str] = []
    for word in str(text).split():
        if font.measure(word) > width:
            return None
        if lines and font.measure(f"{lines[-1]} {word}") <= width:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines or [""]


def fit_tile_font(names: list[str], width: int, height: int, family: str = FONT) -> tuple[int, int]:
    """(points, wrap width in px) of the largest bold font whose wrapped names all fit a width x height tile."""
    pad_x, pad_y = px(8) + px(6), px(6) + px(4)          # button padding + its border and focus ring
    wrap = max(20, width - 2 * pad_x)
    for size in FONT_SIZES:
        f = tkfont.Font(family=family, size=size, weight="bold")
        line = f.metrics("linespace")
        fits = True
        for n in names:
            lines = wrap_lines(n, f, wrap)
            if lines is None or len(lines) * line + 2 * pad_y > height:
                fits = False
                break
        if fits:
            return size, wrap
    return FONT_SIZES[-1], wrap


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
        year_card = card(top)                  # every top box as wide as its content (owner, 2026-12-03, F46)
        year_card.pack(side="left", fill="y")
        ttk.Label(year_card, text="Agricultural year", style="CardTitle.TLabel").pack(anchor="w")
        self.year_box = ttk.Combobox(year_card, state="readonly", width=14, font=("Segoe UI", 12))
        self.year_box.pack(anchor="w", pady=(8, 4))
        self.year_box.bind("<<ComboboxSelected>>", lambda _e: self._year_changed())
        self.year_hint = ttk.Label(year_card, style="CardSub.TLabel")
        self.year_hint.pack(anchor="w")

        # Module 1: three boxes right of the year card, each as wide as its title and buttons, no description
        # (owner, 2026-12-02 F45, 2026-12-03 F46)
        imp = self._box(top, "Import Master List")
        tile_button(imp, "Import Master List", self._import, small=True).pack(side="left", anchor="s")
        side = ttk.Frame(imp, style="CardInner.TFrame")                 # the two small buttons stacked: box stays narrow
        side.pack(side="left", padx=(px(10), 0))
        ttk.Button(side, text="Open input folder",
                   command=lambda: open_folder(import_masterlist_dir(), create=True)).pack(fill="x")
        self.delete_btn = ttk.Button(side, text="Delete Master List…", style="Danger.TButton",
                                     command=self._delete_masterlists)
        self.delete_btn.pack(fill="x", pady=(px(4), 0))
        dist = self._box(top, "Edit Districts")
        tile_button(dist, "Edit Districts", lambda: open_editor(self, DistrictsPage), small=True).pack(side="left")
        crop = self._box(top, "Edit Crops")
        tile_button(crop, "Edit Crops", lambda: open_editor(self, CropsPage), small=True).pack(side="left")

        # two count cards just above the state tiles (owner, 2026-12-04, F47)
        stats = ttk.Frame(body)
        stats.pack(fill="x", pady=(px(16), 0))
        self.stat_states = self._stat(stats, "states with ML")
        self.stat_expts = self._stat(stats, "experiments")

        head = ttk.Frame(body)
        head.pack(fill="x", pady=(px(14), px(6)))
        ttk.Label(head, text="Select a State", style="Section.TLabel").pack(side="left")
        self.grid_hint = ttk.Label(head, style="Sub.TLabel")
        self.grid_hint.pack(side="left", padx=12)

        holder = ttk.Frame(body, height=px(190))          # its size: what is left; the tiles take TILE_AREA of it
        holder.pack(fill="both", expand=True)
        self.grid_frame = ttk.Frame(holder)
        # top left, the first tile in line with the "Select a State" heading (the tiles' own gap pulled back)
        self.grid_frame.place(x=-px(TILE_GAP), y=-px(TILE_GAP), relx=0, rely=0, relwidth=TILE_AREA,
                              relheight=TILE_AREA, anchor="nw")
        self._tile_size = None
        self.grid_frame.bind("<Configure>", lambda e: self._fit_font(e.width, e.height))
        for c in range(COLS):
            self.grid_frame.columnconfigure(c, weight=1, uniform="tile")
        for r in range(ROWS):
            self.grid_frame.rowconfigure(r, weight=1, uniform="tile")
        self.tiles: list[ttk.Button] = []
        for i in range(ROWS * COLS):
            b = ttk.Button(self.grid_frame, style="State.TButton", state="disabled")
            b.grid(row=i // COLS, column=i % COLS, sticky="nsew", padx=px(TILE_GAP), pady=px(TILE_GAP))
            self.tiles.append(b)
        self.refresh()

    @staticmethod
    def _box(top: ttk.Frame, title: str) -> ttk.Frame:
        """One Module 1 box: its title, its buttons at the bottom; as wide as these need (packed left, no expand)
        and as high as the year card. Returns the frame for its buttons."""
        c = card(top)
        c.pack(side="left", fill="y", padx=(px(16), 0))
        ttk.Label(c, text=title, style="CardTitle.TLabel").pack(anchor="w")
        row = ttk.Frame(c, style="CardInner.TFrame")
        row.pack(anchor="w", side="bottom")
        return row

    @staticmethod
    def _stat(row: ttk.Frame, caption: str) -> ttk.Label:
        """A count card: a large number and its caption on one line; returns the number's label."""
        c = card(row, padding=(16, 8))
        c.pack(side="left", padx=(0, px(16)))
        value = ttk.Label(c, style="StatValue.TLabel", text="—")
        value.pack(side="left")
        ttk.Label(c, text=caption, style="StatCaption.TLabel").pack(side="left", padx=(px(8), 0), anchor="s",
                                                                    pady=(0, px(4)))
        return value

    def _delete_masterlists(self) -> None:
        year = self.app.ctx.year
        if not year:
            messagebox.showinfo("Delete Master List", "No Master List has been imported yet.", parent=self)
            return

        def deleted(removed):
            self.refresh()
            self.app.refresh_context()
            messagebox.showinfo("Delete Master List", f"Deleted {len(removed)} Master List(s) of {year}.", parent=self)
        DeleteMasterListDialog(self, year, on_deleted=deleted)

    def _import(self) -> None:
        def done(rep, err):
            if err:
                show_error("Import Master List failed", err)
                return
            self.refresh()
            report_dialog(self, rep, "Master List has errors")
        self.app.run_task("Importing Master Lists…", lambda progress: m01.import_master_lists(progress), done)

    def _fit_font(self, width: int, height: int) -> None:
        """Tile font and wrap width for the tiles' present size (every state name fits its tile)."""
        tile = (width // COLS - 2 * px(TILE_GAP), height // ROWS - 2 * px(TILE_GAP))
        names = tuple(b.cget("text") for b in self.tiles if b.cget("text"))
        if tile[0] < 10 or tile[1] < 10 or (tile, names) == self._tile_size:
            return
        self._tile_size = (tile, names)
        size, wrap = fit_tile_font(list(names), *tile)
        ttk.Style(self).configure("State.TButton", font=(FONT, size, "bold"), wraplength=wrap, justify="center",
                                  padding=(px(8), px(6)))

    def refresh(self) -> None:
        years = repo.masterlist_years()
        self.year_box.configure(values=years, state="readonly" if years else "disabled")
        if years:
            if self.app.ctx.year not in years:
                self.app.ctx.set(year=years[-1])
        elif self.app.ctx.year:                              # every Master List deleted
            self.app.ctx.set(year="", state="")
        if years:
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
        self._tile_size = None
        self._fit_font(self.grid_frame.winfo_width(), self.grid_frame.winfo_height())
        year = self.app.ctx.year
        self.grid_hint.configure(text=f"{active} state(s) have a Master List for {year}" if year
                                 else "Import a Master List to activate the state tiles")
        n = m01.masterlist_counts(year)
        self.stat_states.configure(text=f"{n['with_ml']}/{n['states']}")
        self.stat_expts.configure(text=f"{n['experiments']:,}")
        self.delete_btn.configure(state="normal" if n["with_ml"] else "disabled")
