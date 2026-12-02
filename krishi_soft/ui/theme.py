"""Agriculture theme: wheat-cream background, leaf-green controls, harvest-gold accents.

apply_theme(root) styles every ttk widget; FieldBanner / LeafLogo are drawn on a Canvas (no image
files and no emoji — Tk 8.6 cannot draw characters outside the Basic Multilingual Plane reliably).
"""
from __future__ import annotations

import math
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from krishi_soft.ui.scaling import factor, pad, px

# ---------------------------------------------------------------- palette
P = {
    "bg": "#F7F3E3",            # wheat-cream page background
    "surface": "#FFFDF5",       # cards, tables
    "border": "#DCD3B0",        # dry straw
    "primary": "#2E7D32",       # leaf green
    "primary_dark": "#1B4D20",  # deep field green (sidebar)
    "primary_mid": "#3E8E41",
    "primary_light": "#DCEFD9", # young shoot
    "accent": "#E0A526",        # harvest gold
    "accent_light": "#FBEFC9",
    "soil": "#6D4C35",          # soil brown
    "text": "#26301F",
    "muted": "#6B6A55",
    "disabled_bg": "#EFEBDA",
    "disabled_fg": "#ABA68E",
    "row_alt": "#F3F8EE",
    "select": "#B9DDB4",
    "changed": "#FFE9A8",
    "editable": "#E6F4E4",
    "error": "#B3261E",
    "error_bg": "#FCE8E5",
    "white": "#FFFFFF",
}
FONT = "Segoe UI"


def _set_default_fonts(root: tk.Tk) -> None:
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        tkfont.nametofont(name, root).configure(family=FONT, size=10)


def apply_theme(root: tk.Tk) -> ttk.Style:
    _set_default_fonts(root)
    root.configure(background=P["bg"])
    root.option_add("*TCombobox*Listbox.background", P["surface"])
    root.option_add("*TCombobox*Listbox.selectBackground", P["select"])
    root.option_add("*TCombobox*Listbox.selectForeground", P["text"])
    root.option_add("*TCombobox*Listbox.font", (FONT, 10))

    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=P["bg"], foreground=P["text"], font=(FONT, 10),
                bordercolor=P["border"], lightcolor=P["bg"], darkcolor=P["border"],
                troughcolor=P["disabled_bg"], focuscolor=P["accent"], selectbackground=P["select"],
                selectforeground=P["text"], fieldbackground=P["surface"], insertcolor=P["text"])

    # frames & labels
    s.configure("Card.TFrame", background=P["surface"], relief="solid", borderwidth=1, bordercolor=P["border"])
    s.configure("Card.TLabel", background=P["surface"])
    s.configure("CardInner.TFrame", background=P["surface"])
    s.configure("CardSub.TLabel", background=P["surface"], foreground=P["muted"], font=(FONT, 10))
    s.configure("CardTitle.TLabel", background=P["surface"], foreground=P["primary_dark"], font=(FONT, 12, "bold"))
    s.configure("Sidebar.TFrame", background=P["primary_dark"])
    s.configure("SidebarHead.TLabel", background=P["primary_dark"], foreground=P["accent"], font=(FONT, 9, "bold"))
    s.configure("Toolbar.TFrame", background=P["accent_light"])
    s.configure("Toolbar.TLabel", background=P["accent_light"], foreground=P["soil"], font=(FONT, 10, "bold"))
    s.configure("Status.TFrame", background=P["primary_dark"])
    s.configure("Status.TLabel", background=P["primary_dark"], foreground="#E8F1E4", font=(FONT, 9))
    s.configure("Title.TLabel", foreground=P["primary_dark"], font=(FONT, 18, "bold"))
    s.configure("Sub.TLabel", foreground=P["muted"], font=(FONT, 10))
    s.configure("Section.TLabel", foreground=P["soil"], font=(FONT, 11, "bold"))
    s.configure("Error.TLabel", foreground=P["error"], font=(FONT, 12, "bold"))
    s.configure("Ok.TLabel", foreground=P["primary"], font=(FONT, 12, "bold"))
    s.configure("StatusError.TLabel", foreground=P["error"], font=(FONT, 10, "bold"))     # long status texts
    s.configure("StatusOk.TLabel", foreground=P["primary"], font=(FONT, 10, "bold"))
    s.configure("ErrorBanner.TLabel", background=P["error_bg"], foreground=P["error"],
                font=(FONT, 12, "bold"), padding=pad((12, 8)))
    s.configure("OkBanner.TLabel", background=P["primary_light"], foreground=P["primary_dark"],
                font=(FONT, 12, "bold"), padding=pad((12, 8)))

    # buttons
    s.configure("TButton", background=P["surface"], foreground=P["primary_dark"], bordercolor=P["border"],
                lightcolor=P["surface"], darkcolor=P["surface"], padding=pad((12, 6)), font=(FONT, 10))
    s.map("TButton",
          background=[("disabled", P["disabled_bg"]), ("pressed", P["select"]), ("active", P["primary_light"])],
          foreground=[("disabled", P["disabled_fg"])],
          bordercolor=[("active", P["primary"])])
    s.configure("Tile.TButton", background=P["primary"], foreground=P["white"], bordercolor=P["primary_dark"],
                lightcolor=P["primary_mid"], darkcolor=P["primary_dark"], font=(FONT, 14, "bold"), padding=pad((30, 18)))
    s.map("Tile.TButton",
          background=[("disabled", P["disabled_bg"]), ("pressed", P["primary_dark"]), ("active", P["primary_mid"])],
          foreground=[("disabled", P["disabled_fg"])],
          lightcolor=[("active", P["primary_mid"])])
    s.configure("Small.Tile.TButton", font=(FONT, 13, "bold"), padding=pad((30, 9)))     # Tile, compact (page tops)
    s.configure("State.TButton", background=P["surface"], foreground=P["primary_dark"], bordercolor=P["primary_light"],
                lightcolor=P["surface"], darkcolor=P["primary_light"], font=(FONT, 11, "bold"), padding=pad((6, 14)))
    s.map("State.TButton",
          background=[("disabled", P["disabled_bg"]), ("pressed", P["select"]), ("active", P["accent_light"])],
          foreground=[("disabled", P["disabled_fg"])],
          bordercolor=[("disabled", P["border"]), ("active", P["accent"])],
          darkcolor=[("active", P["accent"])])
    for name, bg in (("Nav.TButton", P["primary_dark"]), ("NavActive.TButton", P["primary"]),
                     ("NavSub.TButton", P["primary_dark"]), ("NavSubActive.TButton", P["primary"])):
        sub = "Sub" in name                                   # sub-modules (7.1 ...): smaller, tighter rows
        s.configure(name, background=bg, foreground="#EAF3E6", bordercolor=bg, lightcolor=bg, darkcolor=bg,
                    font=(FONT, 9 if sub else 10, "bold" if "Active" in name else "normal"),
                    padding=pad((14, 5)) if sub else pad((14, 9)), anchor="w", focuscolor=bg)
        s.map(name, background=[("active", P["primary_mid"])], foreground=[("active", P["white"])],
              lightcolor=[("active", P["primary_mid"])], darkcolor=[("active", P["primary_mid"])],
              bordercolor=[("active", P["primary_mid"])])
    s.configure("NavActive.TButton", foreground=P["accent_light"])
    s.configure("NavSubActive.TButton", foreground=P["accent_light"])
    s.configure("Home.TButton", background=P["accent"], foreground=P["primary_dark"], bordercolor=P["accent"],
                lightcolor=P["accent"], darkcolor=P["accent"], font=(FONT, 10, "bold"), padding=pad((12, 6)))
    s.map("Home.TButton", background=[("active", "#EBBA4A")])

    # inputs
    s.configure("TEntry", fieldbackground=P["surface"], bordercolor=P["border"], padding=pad(5))
    s.map("TEntry", bordercolor=[("focus", P["primary"])], lightcolor=[("focus", P["primary_light"])])
    s.configure("TCombobox", fieldbackground=P["surface"], background=P["primary_light"], arrowcolor=P["primary_dark"],
                bordercolor=P["border"], padding=pad(4))
    s.map("TEntry", fieldbackground=[("readonly", P["disabled_bg"]), ("disabled", P["disabled_bg"])],
          foreground=[("disabled", P["disabled_fg"])])                      # read-only fields look so (Module 1.2)
    s.map("TCombobox", fieldbackground=[("readonly", P["surface"]), ("disabled", P["disabled_bg"])],
          bordercolor=[("focus", P["primary"])], arrowcolor=[("disabled", P["disabled_fg"])])

    # tables
    s.configure("Treeview", background=P["surface"], fieldbackground=P["surface"], foreground=P["text"],
                rowheight=tkfont.Font(root, font=(FONT, 10)).metrics("linespace") + px(8), bordercolor=P["border"], font=(FONT, 10))
    s.map("Treeview", background=[("selected", P["select"])], foreground=[("selected", P["text"])])
    s.configure("Treeview.Heading", background=P["primary"], foreground=P["white"], font=(FONT, 10, "bold"),
                bordercolor=P["primary_dark"], lightcolor=P["primary"], darkcolor=P["primary_dark"], padding=pad((6, 5)))
    s.map("Treeview.Heading", background=[("active", P["primary_mid"])])

    # notebook, progress, scrollbars, separators
    s.configure("TNotebook", background=P["bg"], bordercolor=P["border"], tabmargins=(2, 4, 2, 0))
    s.configure("TNotebook.Tab", background="#E9E2C6", foreground=P["soil"], padding=pad((12, 6)), bordercolor=P["border"],
                font=(FONT, 10))
    s.map("TNotebook.Tab", background=[("selected", P["surface"]), ("active", P["accent_light"])],
          foreground=[("selected", P["primary_dark"])], font=[("selected", (FONT, 10, "bold"))])
    s.configure("TProgressbar", background=P["accent"], troughcolor="#2C5F30", bordercolor=P["primary_dark"],
                lightcolor=P["accent"], darkcolor=P["accent"])
    for orient in ("Vertical", "Horizontal"):
        s.configure(f"{orient}.TScrollbar", background=P["primary_light"], troughcolor=P["bg"],
                    bordercolor=P["border"], arrowcolor=P["primary_dark"], lightcolor=P["primary_light"],
                    darkcolor=P["primary_light"])
        s.map(f"{orient}.TScrollbar", background=[("active", P["select"])])
    s.configure("TSeparator", background=P["border"])
    s.configure("TPanedwindow", background=P["bg"])
    _tick_checkbuttons(root, s)
    return s


def _box_image(root: tk.Tk, size: int, fill: str, border: str, tick: str | None) -> tk.PhotoImage:
    """A check box drawn pixel by pixel: rounded square, optional tick mark (anti-aliased); a transparent strip on the
    right keeps the label off the box."""
    img = tk.PhotoImage(master=root, width=size + max(4, size // 3), height=size)
    a, b, c = (0.22 * size, 0.52 * size), (0.42 * size, 0.72 * size), (0.78 * size, 0.30 * size)

    def seg(px, py, p, q):
        (x1, y1), (x2, y2) = p, q
        dx, dy = x2 - x1, y2 - y1
        k = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - (x1 + k * dx), py - (y1 + k * dy))

    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            corner = (x in (0, size - 1)) and (y in (0, size - 1))
            if corner:
                color = P["surface"]
            elif x in (0, size - 1) or y in (0, size - 1):
                color = border
            else:
                color = fill
                if tick:
                    d = min(seg(x + 0.5, y + 0.5, a, b), seg(x + 0.5, y + 0.5, b, c)) - 0.09 * size
                    if d < 0.5:
                        color = _mix(fill, tick, max(0.0, min(1.0, (0.5 - d) / 0.9)))
            row.append(color)
        rows.append("{" + " ".join(row) + "}")
    img.put(" ".join(rows), to=(0, 0))
    return img


def _tick_checkbuttons(root: tk.Tk, s: ttk.Style) -> None:
    """Check boxes show a tick (✓) when selected — the clam theme draws a cross."""
    size = max(14, round(16 * float(root.tk.call("tk", "scaling")) / 1.333))
    imgs = {"off": _box_image(root, size, P["surface"], P["muted"], None),
            "on": _box_image(root, size, P["primary"], P["primary_dark"], P["white"]),
            "off_dis": _box_image(root, size, P["disabled_bg"], P["disabled_fg"], None),
            "on_dis": _box_image(root, size, P["disabled_bg"], P["disabled_fg"], P["disabled_fg"]),
            "off_act": _box_image(root, size, P["primary_light"], P["primary"], None)}
    root._tick_images = imgs                          # keep references (Tk images are garbage-collected)
    if "Tick.indicator" not in s.element_names():
        s.element_create("Tick.indicator", "image", imgs["off"],
                         ("selected", "disabled", imgs["on_dis"]), ("disabled", imgs["off_dis"]),
                         ("selected", imgs["on"]), ("active", imgs["off_act"]), padding=pad((0, 0, 6, 0)), sticky="")
    s.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("Tick.indicator", {"side": "left", "sticky": ""}),
        ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [("Checkbutton.label", {"sticky": "nswe"})]})]})])
    s.configure("TCheckbutton", padding=pad((2, 2)))
    s.map("TCheckbutton", background=[("active", P["bg"])])
    s.configure("Card.TCheckbutton", background=P["surface"])
    s.map("Card.TCheckbutton", background=[("active", P["surface"])])
    s.configure("TRadiobutton", indicatorsize=px(13), indicatormargin=pad((0, 0, 6, 0)))
    s.configure("Card.TRadiobutton", background=P["surface"], padding=pad((2, 2)))
    s.map("Card.TRadiobutton", background=[("active", P["surface"])])


# ---------------------------------------------------------------- drawn artwork
def _mix(c1: str, c2: str, t: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def draw_wheat(c: tk.Canvas, x: float, base: float, height: float, lean: float = 0.0, color: str = "#C9971C",
               k: float = 1.0) -> None:
    """One wheat stalk: stem + ear of paired grains + awns (k: pixel scale of grains and lines)."""
    top_x, top_y = x + lean, base - height
    c.create_line(x, base, top_x, top_y + height * 0.32, fill=_mix(color, "#6B8E23", 0.55), width=2 * k, smooth=True)
    ear = height * 0.34
    for k in range(6):
        t = k / 6
        gx = top_x - lean * 0.15 * t
        gy = top_y + ear * (1 - t)
        for side in (-1, 1):
            c.create_oval(gx + (side * 4 - 3) * k, gy - 4 * k, gx + (side * 4 + 3) * k, gy + 4 * k, fill=color,
                          outline=_mix(color, "#000000", 0.25))
            c.create_line(gx + side * 5 * k, gy - 3 * k, gx + side * 9 * k, gy - 11 * k, fill=_mix(color, "#000000", 0.15))
    c.create_line(top_x, top_y, top_x + lean * 0.1, top_y - 10 * k, fill=color, width=2 * k)


def draw_leaf(c: tk.Canvas, cx: float, cy: float, size: float, angle: float = -35,
              fill: str = P["primary"], vein: str = P["primary_light"]) -> None:
    pts = []
    for i in range(41):
        t = math.pi * i / 40
        x, y = size * math.cos(t), size * 0.42 * math.sin(t) * (1 if i <= 40 else -1)
        pts.append((x, y))
    pts += [(x, -y) for x, y in reversed(pts)]
    a = math.radians(angle)
    rot = [(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)) for x, y in pts]
    c.create_polygon(*[v for p in rot for v in p], fill=fill, outline=_mix(fill, "#000000", 0.25), smooth=True)
    c.create_line(cx - size * math.cos(a) * 0.9, cy - size * math.sin(a) * 0.9,
                  cx + size * math.cos(a) * 0.9, cy + size * math.sin(a) * 0.9, fill=vein, width=1)


class FieldBanner(tk.Canvas):
    """A farm landscape: sky gradient, sun, rolling hills, ploughed field, wheat; title text on the left."""

    def __init__(self, master, title: str, subtitle: str = "", height: int = 160, compact: bool = False):
        super().__init__(master, height=px(height), highlightthickness=0, background=P["bg"])
        self.title, self.subtitle, self.compact = title, subtitle, compact
        self.right_text = ""
        self.bind("<Configure>", lambda _e: self.redraw())

    def set_text(self, title: str | None = None, subtitle: str | None = None, right: str | None = None) -> None:
        if title is not None:
            self.title = title
        if subtitle is not None:
            self.subtitle = subtitle
        if right is not None:
            self.right_text = right
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        k = factor()                                   # pixel sizes of the drawing follow the window's scale
        w, h = max(self.winfo_width(), px(400)), int(self["height"])
        for y in range(0, h, 2):                                             # sky
            self.create_rectangle(0, y, w, y + 2, outline="", fill=_mix("#BFE2F0", "#F6F0D6", y / h))
        sx, sy, r = w - (90 if self.compact else 150) * k, h * (0.42 if self.compact else 0.34), h * (0.2 if self.compact else 0.17)
        for k, col in enumerate(("#FFF3C8", "#FFE59A", "#F7C948")):          # sun with glow
            rr = r * (1.8 - 0.4 * k)
            self.create_oval(sx - rr, sy - rr, sx + rr, sy + rr, fill=col, outline="")
        step = max(10, px(40))
        far = [(x, h * 0.62 + math.sin(x / (140 * k)) * h * 0.06 + math.sin(x / (57 * k)) * h * 0.02)
               for x in range(0, w + step, step)]
        self.create_polygon(0, h, *[v for p in far for v in p], w, h, fill="#A9CF7A", outline="", smooth=True)
        near = [(x, h * 0.76 + math.sin(x / (210 * k) + 1.3) * h * 0.05) for x in range(0, w + step, step)]
        self.create_polygon(0, h, *[v for p in near for v in p], w, h, fill="#6FA845", outline="", smooth=True)
        for j in range(1, 6):                                                # furrows
            y0 = h * 0.79 + j * h * 0.045
            pts = [(x, y0 + math.sin(x / (210 * k) + 1.3) * h * 0.05 * (1 - j / 7)) for x in range(0, w + step, step)]
            self.create_line(*[v for p in pts for v in p], fill="#5A9038", width=px(2), smooth=True)
        self.create_rectangle(0, h - px(4), w, h, fill=P["accent"], outline="")  # gold rule
        if not self.compact:
            for i, x in enumerate(range(w - px(420), w - px(40), px(26))):   # wheat on the right
                draw_wheat(self, x, h - px(6), h * (0.42 + 0.08 * math.sin(i * 1.7)), lean=px(6) * math.sin(i * 0.9),
                           k=k)
        else:
            for i, x in enumerate(range(w - px(230), w - px(160), px(18))):
                draw_wheat(self, x, h - px(6), h * 0.55, lean=px(4) * math.sin(i), k=k)
        # logo + text
        lx, ly = (px(34), h * 0.42) if self.compact else (px(52), h * 0.36)
        size = px(15) if self.compact else px(26)
        self.create_oval(lx - size * 1.25, ly - size * 1.25, lx + size * 1.25, ly + size * 1.25,
                         fill=P["surface"], outline=P["accent"], width=px(2))
        draw_leaf(self, lx - size * 0.15, ly + size * 0.1, size * 0.8, angle=-50)
        draw_leaf(self, lx + size * 0.35, ly - size * 0.15, size * 0.55, angle=-125, fill="#66A33D")
        tx = lx + size * 1.25 + px(14)
        tsize, ssize = (17, 10) if self.compact else (30, 12)
        ty, sy_ = (ly - px(9), ly + px(14)) if self.compact else (ly - px(8), ly + px(26))
        self.create_text(tx + 1, ty + 1, text=self.title, anchor="w", font=(FONT, tsize, "bold"), fill="#FFFFFF")
        self.create_text(tx, ty, text=self.title, anchor="w", font=(FONT, tsize, "bold"), fill=P["primary_dark"])
        if self.subtitle:
            self.create_text(tx + px(2), sy_, text=self.subtitle, anchor="w", font=(FONT, ssize), fill=P["soil"])
        if self.right_text:
            self.create_text(w - px(260), ly, text=self.right_text, anchor="e", font=(FONT, 13, "bold"),
                             fill=P["primary_dark"])


def app_icon(root: tk.Tk) -> tk.PhotoImage:
    """A 32x32 leaf-on-gold icon generated pixel by pixel (kept referenced on root)."""
    n = 32
    img = tk.PhotoImage(width=n, height=n)
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            dx, dy = x - 15.5, y - 15.5
            if dx * dx + dy * dy > 15.5 ** 2:
                row.append(P["bg"])
                continue
            # leaf: ellipse rotated -45 degrees
            u, v = (dx + dy) / math.sqrt(2), (dy - dx) / math.sqrt(2)
            inside = (u / 13) ** 2 + (v / 6) ** 2 <= 1
            if inside:
                row.append(P["primary_light"] if abs(v) < 0.7 else P["primary"])
            else:
                row.append(P["accent"])
        rows.append("{" + " ".join(row) + "}")
    img.put(" ".join(rows))
    root.iconphoto(True, img)
    root._krishi_icon = img          # keep a reference
    return img
