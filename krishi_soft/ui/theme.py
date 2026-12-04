"""Agriculture theme, glossy / glass on a pastel palette (owner, 2026-12-04, README §5, §8 F47): mint-mist page,
frosted-glass cards (rounded, white top sheen, soft shadow), glossy sage-green buttons (light upper band, deeper base),
pastel wheat, sky and clay accents.

apply_theme(root) styles every ttk widget. The gloss and the glass are pixel images made here at start-up (Tk has no
transparency or gradients for widgets): 9-slice ttk image elements (_rounded) with the gloss in the fixed borders and
a large flat middle (MIDDLE px) that Tk repeats to stretch them — few draws per widget, so repaints stay as quick
as the plain theme (F48); corners outside the shape are transparent. FieldBanner / LeafLogo are drawn on a Canvas (no
image files and no emoji — Tk 8.6 cannot draw characters outside the Basic Multilingual Plane reliably).
"""
from __future__ import annotations

import math
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from krishi_soft.ui.scaling import factor, pad, px

# ---------------------------------------------------------------- palette
P = {
    "bg": "#EEF5EC",            # mint mist page background
    "surface": "#FBFDF9",       # frosted glass: cards, tables
    "border": "#CADFC6",        # pale sage edge
    "primary": "#4E9A66",       # sage leaf (glossy buttons, headings)
    "primary_dark": "#2C5E3D",  # deep sage: titles, text on pastel
    "primary_mid": "#69B07E",
    "primary_light": "#DDF0DF", # young shoot
    "accent": "#EDC36B",        # pastel harvest gold
    "accent_light": "#FCF2D9",  # wheat cream
    "sky": "#D9ECF6",           # pastel sky
    "clay": "#F4D9C8",          # pastel clay / peach
    "soil": "#86664B",          # soft soil brown
    "sidebar": "#DCEADB",       # pastel sage glass (left pane)
    "sidebar_hover": "#C9E2CB",
    "status": "#3F7A53",        # status bar
    "text": "#273427",
    "muted": "#687663",
    "disabled_bg": "#EDF0EA",
    "disabled_fg": "#A7B0A2",
    "row_alt": "#F3F9F1",
    "select": "#C5E5CB",
    "changed": "#FFEBB0",
    "editable": "#E5F4E6",
    "error": "#B3261E",
    "error_bg": "#FBE5E1",
    "danger": "#F5D3CC",        # pastel red (delete buttons)
    "white": "#FFFFFF",
    "shadow": "#9DB59A",        # glass shadow tint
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
                bordercolor=P["border"], lightcolor=P["surface"], darkcolor=P["border"],
                troughcolor=P["disabled_bg"], focuscolor=P["accent"], selectbackground=P["select"],
                selectforeground=P["text"], fieldbackground=P["surface"], insertcolor=P["text"])

    # frames & labels — cards are frosted glass (rounded image, white sheen, soft shadow)
    _glass_elements(root, s)
    s.layout("Card.TFrame", [("Glass.card", {"sticky": "nswe"})])
    s.configure("Card.TFrame", background=P["surface"])
    s.configure("Card.TLabel", background=P["surface"])
    s.configure("CardInner.TFrame", background=P["surface"])
    s.configure("CardSub.TLabel", background=P["surface"], foreground=P["muted"], font=(FONT, 10))
    s.configure("CardTitle.TLabel", background=P["surface"], foreground=P["primary_dark"], font=(FONT, 12, "bold"))
    s.configure("StatValue.TLabel", background=P["surface"], foreground=P["primary_dark"], font=(FONT, 20, "bold"))
    s.configure("StatCaption.TLabel", background=P["surface"], foreground=P["soil"], font=(FONT, 11, "bold"))
    s.configure("Sidebar.TFrame", background=P["sidebar"])
    s.configure("SidebarHead.TLabel", background=P["sidebar"], foreground=P["soil"], font=(FONT, 9, "bold"))
    s.configure("Toolbar.TFrame", background=P["accent_light"])
    s.configure("Toolbar.TLabel", background=P["accent_light"], foreground=P["soil"], font=(FONT, 10, "bold"))
    s.configure("Status.TFrame", background=P["status"])
    s.configure("Status.TLabel", background=P["status"], foreground="#F1F8EF", font=(FONT, 9))
    s.configure("Title.TLabel", foreground=P["primary_dark"], font=(FONT, 18, "bold"))
    s.configure("Sub.TLabel", foreground=P["muted"], font=(FONT, 10))
    s.configure("Section.TLabel", foreground=P["soil"], font=(FONT, 11, "bold"))
    s.configure("Error.TLabel", foreground=P["error"], font=(FONT, 12, "bold"))
    s.configure("Ok.TLabel", foreground=P["primary"], font=(FONT, 12, "bold"))
    s.configure("StatusError.TLabel", foreground=P["error"], font=(FONT, 10, "bold"))     # long status texts
    s.configure("StatusOk.TLabel", foreground=P["primary_dark"], font=(FONT, 10, "bold"))
    s.configure("ErrorBanner.TLabel", background=P["error_bg"], foreground=P["error"],
                font=(FONT, 12, "bold"), padding=pad((12, 8)))
    s.configure("OkBanner.TLabel", background=P["primary_light"], foreground=P["primary_dark"],
                font=(FONT, 12, "bold"), padding=pad((12, 8)))

    # buttons — glossy: rounded image with a light upper band (Button.border replaced by Gloss.<kind>)
    plain = s.layout("TButton")                       # clam's own layout, kept for the flat left-pane buttons
    for style, kind, fg, font, padding in (
            ("TButton", "glass", P["primary_dark"], (FONT, 10), (12, 6)),
            ("Tile.TButton", "leaf", P["white"], (FONT, 14, "bold"), (30, 18)),
            ("Small.Tile.TButton", "leaf", P["white"], (FONT, 13, "bold"), (30, 9)),
            ("Home.TButton", "wheat", P["primary_dark"], (FONT, 10, "bold"), (12, 6)),
            ("Danger.TButton", "clay", P["error"], (FONT, 10, "bold"), (12, 6)),
            ("State.TButton", "tile", P["primary_dark"], (FONT, 11, "bold"), (6, 14))):
        s.layout(style, [(f"Gloss.{kind}", {"sticky": "nswe", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})])
        s.configure(style, foreground=fg, font=font, padding=pad(padding), anchor="center",
                    background=GLOSS[kind]["base"][0])
        s.map(style, foreground=[("disabled", P["disabled_fg"])], background=[])
    for name, active in (("Nav.TButton", False), ("NavActive.TButton", True),
                         ("NavSub.TButton", False), ("NavSubActive.TButton", True)):
        sub = "Sub" in name                                   # sub-modules (6.2 ...): smaller, tighter rows
        bg = P["primary_mid"] if active else P["sidebar"]
        fg = P["white"] if active else P["primary_dark"]
        s.layout(name, plain)
        s.configure(name, background=bg, foreground=fg, bordercolor=bg, lightcolor=bg, darkcolor=bg,
                    font=(FONT, 9 if sub else 10, "bold" if active else "normal"),
                    padding=pad((14, 5)) if sub else pad((14, 9)), anchor="w", focuscolor=bg)
        hover = P["primary"] if active else P["sidebar_hover"]
        s.map(name, background=[("active", hover)], foreground=[("active", P["white"] if active else P["primary_dark"])],
              lightcolor=[("active", hover)], darkcolor=[("active", hover)], bordercolor=[("active", hover)])

    # inputs
    s.configure("TEntry", fieldbackground=P["white"], bordercolor=P["border"], lightcolor=P["white"], padding=pad(5))
    s.map("TEntry", bordercolor=[("focus", P["primary"])], lightcolor=[("focus", P["primary_light"])],
          fieldbackground=[("readonly", P["disabled_bg"]), ("disabled", P["disabled_bg"])],
          foreground=[("disabled", P["disabled_fg"])])                      # read-only fields look so (Module 1.2)
    s.configure("TCombobox", fieldbackground=P["white"], background=P["primary_light"], arrowcolor=P["primary_dark"],
                bordercolor=P["border"], lightcolor=P["white"], darkcolor=P["border"], padding=pad(4))
    s.map("TCombobox", fieldbackground=[("readonly", P["white"]), ("disabled", P["disabled_bg"])],
          background=[("active", P["select"])],
          bordercolor=[("focus", P["primary"])], arrowcolor=[("disabled", P["disabled_fg"])])

    # tables — pastel heading band, airy rows
    s.configure("Treeview", background=P["surface"], fieldbackground=P["surface"], foreground=P["text"],
                rowheight=tkfont.Font(root, font=(FONT, 10)).metrics("linespace") + px(8), bordercolor=P["border"],
                lightcolor=P["surface"], darkcolor=P["border"], font=(FONT, 10))
    s.map("Treeview", background=[("selected", P["select"])], foreground=[("selected", P["text"])])
    s.configure("Treeview.Heading", background="#B9DDBF", foreground=P["primary_dark"], font=(FONT, 10, "bold"),
                bordercolor=P["border"], lightcolor="#D8EDDB", darkcolor="#9ECBA6", padding=pad((6, 5)), relief="flat")
    s.map("Treeview.Heading", background=[("active", "#CDE8D1")])

    # notebook, progress, scrollbars, separators
    s.configure("TNotebook", background=P["bg"], bordercolor=P["border"], lightcolor=P["surface"],
                darkcolor=P["border"], tabmargins=(2, 4, 2, 0))
    s.configure("TNotebook.Tab", background="#E1EDDD", foreground=P["soil"], padding=pad((12, 6)),
                bordercolor=P["border"], lightcolor="#F4FAF2", darkcolor=P["border"], font=(FONT, 10))
    s.map("TNotebook.Tab", background=[("selected", P["surface"]), ("active", P["accent_light"])],
          foreground=[("selected", P["primary_dark"])], font=[("selected", (FONT, 10, "bold"))],
          lightcolor=[("selected", P["white"])])
    s.configure("TProgressbar", background=P["accent"], troughcolor="#2F6342", bordercolor=P["status"],
                lightcolor="#F6DA9B", darkcolor=P["accent"])
    for orient in ("Vertical", "Horizontal"):
        s.configure(f"{orient}.TScrollbar", background="#CFE6D2", troughcolor=P["bg"], bordercolor=P["border"],
                    arrowcolor=P["primary_dark"], lightcolor="#E7F3E8", darkcolor="#B8D8BD", gripcount=0)
        s.map(f"{orient}.TScrollbar", background=[("active", P["select"])])
    s.configure("TSeparator", background=P["border"])
    s.configure("TPanedwindow", background=P["bg"])
    _tick_checkbuttons(root, s)
    return s


# ---------------------------------------------------------------- gloss and glass images
# kind -> state -> (top of the upper band, bottom of the upper band, base, bottom edge, border)
GLOSS = {
    "leaf": {"base": ("#5FA878", "#4E9A66"), "active": ("#76BC8D", "#5FAA76"), "pressed": ("#4A8E61", "#3F8255"),
             "edge": "#3B7A50"},
    "glass": {"base": ("#FFFFFF", "#F3F8F1"), "active": ("#FFFFFF", "#E6F3E7"), "pressed": ("#E3F0E3", "#D5E9D7"),
              "edge": "#BFD6BC"},
    "wheat": {"base": ("#F6D58C", "#EDC36B"), "active": ("#F9E0A6", "#F1CC80"), "pressed": ("#E3B65A", "#D8A946"),
              "edge": "#CFA54F"},
    "clay": {"base": ("#FBE4DF", "#F5D3CC"), "active": ("#FDEDEA", "#F8DCD6"), "pressed": ("#EFC2B9", "#E8B3A8"),
             "edge": "#DDA89C"},
    "tile": {"base": ("#FFFFFF", "#F5FAF3"), "active": ("#FFFCF0", "#FBF0D2"), "pressed": ("#E8F4E8", "#D8ECDB"),
             "edge": "#BFDCC3"},
}
DISABLED = ("#F3F5F0", "#ECEFE8")


def _shape_distance(x: float, y: float, x0: float, y0: float, x1: float, y1: float, r: float) -> float:
    """Signed distance of (x, y) to a rounded rectangle (negative inside)."""
    dx = max(x0 + r - x, x - (x1 - r), 0.0)
    dy = max(y0 + r - y, y - (y1 - r), 0.0)
    if dx > 0 and dy > 0:
        return math.hypot(dx, dy) - r
    return max(x0 - x, x - x1, y0 - y, y - y1)


MIDDLE = 256       # stretched middle of every gloss / glass image: Tk tiles it, so a large flat block = few draws


def _rounded(root: tk.Misc, side: int, top: int, bottom: int, radius: int, fill, edge: str, back: str,
             shadow: int = 0, sheen: str | None = None) -> tk.PhotoImage:
    """A rounded-rectangle image for a 9-slice ttk element with borders (side, top, side, bottom) around a flat
    MIDDLE x MIDDLE block. fill(y) colours row y of the body (constant over the middle rows, so stretching repeats
    one colour); the gloss / sheen lives in the fixed top border. `edge` = 1-px rim, `sheen` = 1-px highlight under
    the top rim, `shadow` px of soft shadow below; pixels outside are transparent (anti-aliased against `back`).

    Speed (F48): Tk draws a stretched image element by repeating its middle slice; the F47 images had a 2-4 px
    middle, so a large card or tile needed thousands of draws per repaint (window resize 5-10 s). Here the middle
    is 256 px and the image is made row by row (only the rounded sides pixel by pixel)."""
    w, h = 2 * side + MIDDLE, top + MIDDLE + bottom
    img = tk.PhotoImage(master=root, width=w, height=h)
    x0, y0, x1, y1 = 0.5, 0.5, w - 0.5, h - 0.5 - shadow
    clear = []

    def pixel(x: int, y: int) -> str | None:
        cx, cy = x + 0.5, y + 0.5
        d = _shape_distance(cx, cy, x0, y0, x1, y1, radius)
        cover = max(0.0, min(1.0, 0.5 - d))
        if cover > 0:
            color = edge if d > -1.0 else fill(y)
            if sheen and -2.0 < d <= -1.0 and cy < y0 + radius:
                color = sheen
            return _mix(back, color, cover) if cover < 1 else color
        if shadow:
            sd = _shape_distance(cx, cy, x0 + 1, y0 + shadow, x1 - 1, y1 + shadow, radius)
            a = max(0.0, min(1.0, (shadow - sd) / (2.0 * shadow))) * 0.45 if sd < shadow else 0.0
            if a > 0.03:
                return _mix(back, P["shadow"], a)
        return None

    def row_at(y: int) -> None:
        left = [pixel(x, y) for x in range(side)]
        line = left + [None] * MIDDLE + left[::-1]
        mid = pixel(w // 2, y) or back
        img.put(mid, to=(side, y, side + MIDDLE, y + 1))
        for x, c in enumerate(line):
            if x >= side and x < side + MIDDLE:
                continue
            if c is None:
                img.put(back, to=(x, y, x + 1, y + 1))
                clear.append((x, y))
            else:
                img.put(c, to=(x, y, x + 1, y + 1))

    for y in list(range(top)) + list(range(top + MIDDLE, h)):
        row_at(y)
    # middle rows: one colour per column band (rows are identical)
    row_at(top)
    left = [pixel(x, top) for x in range(side)]
    for x, c in enumerate(left + [None] * MIDDLE + left[::-1]):
        if side <= x < side + MIDDLE:
            continue
        img.put(c or back, to=(x, top, x + 1, top + MIDDLE))
    img.put(pixel(w // 2, top) or back, to=(side, top, side + MIDDLE, top + MIDDLE))
    for x, y in clear:
        img.transparency_set(x, y, True)
    return img


def _band(top_hi: str, mid: str, base: str, bottom: str, top: int, bottom_start: int, height: int):
    """Glossy fill by image row: a light band over the top border (top_hi -> mid), the base colour over the middle,
    darkening a little through the bottom border."""
    def fill(y: int) -> str:
        if y < top:
            return _mix(top_hi, mid, y / max(1, top - 1))
        if y < bottom_start:
            return base
        return _mix(base, bottom, (y - bottom_start + 1) / max(1, height - bottom_start) * 0.6)
    return fill


def _glass_elements(root: tk.Misc, s: ttk.Style) -> None:
    """Gloss.<kind> button borders (normal / active / pressed / disabled) and the Glass.card frame."""
    imgs = getattr(root, "_gloss_images", None) or {}
    root._gloss_images = imgs                         # keep references (Tk images are garbage-collected)
    r = max(4, px(7))
    side, top, bottom = r + 1, max(r + 1, px(12)), r + 1
    h = top + MIDDLE + bottom
    for kind, spec in GLOSS.items():
        name = f"Gloss.{kind}"
        made = {}
        for state in ("base", "active", "pressed"):
            hi, base = spec[state]
            fill = _band(_mix(hi, P["white"], 0.55), _mix(hi, base, 0.35), base, _mix(base, spec["edge"], 0.5),
                         top, top + MIDDLE, h)
            made[state] = _rounded(root, side, top, bottom, r, fill, spec["edge"], P["bg"],
                                   sheen=_mix(hi, P["white"], 0.8))
        made["disabled"] = _rounded(root, side, top, bottom, r,
                                    _band(DISABLED[0], DISABLED[0], DISABLED[1], DISABLED[1], top, top + MIDDLE, h),
                                    "#D6DCD2", P["bg"])
        imgs[kind] = made
        if name not in s.element_names():
            s.element_create(name, "image", made["base"], ("disabled", made["disabled"]),
                             ("pressed", made["pressed"]), ("active", made["active"]),
                             border=(side, top, side, bottom), padding=0, sticky="nswe",
                             width=2 * side, height=top + bottom)      # min size = borders, not the image
    cr, sh = max(6, px(11)), max(2, px(3))
    cside, ctop, cbottom = cr + 1, cr + 1, cr + sh + 1
    card = _rounded(root, cside, ctop, cbottom, cr,
                    lambda y: _mix("#FFFFFF", P["surface"], min(1.0, y / max(1, ctop))), P["border"], P["bg"],
                    shadow=sh, sheen=P["white"])
    imgs["card"] = card
    if "Glass.card" not in s.element_names():
        s.element_create("Glass.card", "image", card, border=(cside, ctop, cside, cbottom), padding=0,
                         sticky="nswe", width=2 * cside, height=ctop + cbottom)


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
        sky = lambda y: _mix("#CFE8F4", "#F7F4E2", y / h)                    # pastel sky
        for y in range(0, h, 2):
            self.create_rectangle(0, y, w, y + 2, outline="", fill=sky(y))
        sx, sy, r = w - (90 if self.compact else 150) * k, h * (0.42 if self.compact else 0.34), h * (0.2 if self.compact else 0.17)
        for k, col in enumerate(("#FFF3C8", "#FFE59A", "#F7C948")):          # sun with glow
            rr = r * (1.8 - 0.4 * k)
            self.create_oval(sx - rr, sy - rr, sx + rr, sy + rr, fill=col, outline="")
        step = max(10, px(40))
        far = [(x, h * 0.62 + math.sin(x / (140 * k)) * h * 0.06 + math.sin(x / (57 * k)) * h * 0.02)
               for x in range(0, w + step, step)]
        self.create_polygon(0, h, *[v for p in far for v in p], w, h, fill="#C2DFA4", outline="", smooth=True)
        near = [(x, h * 0.76 + math.sin(x / (210 * k) + 1.3) * h * 0.05) for x in range(0, w + step, step)]
        self.create_polygon(0, h, *[v for p in near for v in p], w, h, fill="#95C77F", outline="", smooth=True)
        for j in range(1, 6):                                                # furrows
            y0 = h * 0.79 + j * h * 0.045
            pts = [(x, y0 + math.sin(x / (210 * k) + 1.3) * h * 0.05 * (1 - j / 7)) for x in range(0, w + step, step)]
            self.create_line(*[v for p in pts for v in p], fill="#7FB46B", width=px(2), smooth=True)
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
        if not self.compact:                         # frosted glass behind the title: the sky mixed with white
            gx0, gy0 = lx - size * 1.25 - px(14), h * 0.07
            gx1 = lx + size * 1.25 + px(14) + max(tkfont.Font(font=(FONT, 30, "bold")).measure(self.title),
                                                  tkfont.Font(font=(FONT, 12)).measure(self.subtitle)) + px(26)
            gy1, rr = h * 0.6, px(14)
            for y in range(int(gy0), int(gy1)):
                dy = max(gy0 + rr - y, y - (gy1 - rr), 0)
                inset = rr - math.sqrt(max(0.0, rr * rr - dy * dy)) if dy > 0 else 0
                self.create_line(gx0 + inset, y, gx1 - inset, y, fill=_mix(sky(y), "#FFFFFF", 0.5))
            self.create_line(gx0 + rr, gy0 + 1, gx1 - rr, gy0 + 1, fill="#FFFFFF")       # glass top edge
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
