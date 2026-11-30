"""One scale factor for the whole window (README §5.2, §8 F28).

The layout is designed for DESIGN_W x DESIGN_H pixels at 100 % Windows scaling (96 dpi). At start-up the factor is
  Windows scaling (dpi / 96)  x  fit,   fit = min(1, what the screen's work area holds / the design size)
(fit never below MIN_FIT; below that the pages scroll — ui/scroll.FitScroll). Fonts (in points) follow through
`tk scaling`; pixel sizes (paddings, banner heights, row heights) go through px(). The same window therefore looks
the same on 100 / 125 / 150 / 175 % scaling and on 1366x768 up to 4K screens, only larger or smaller.
"""
from __future__ import annotations

import ctypes
import tkinter as tk

DESIGN_W, DESIGN_H = 1280, 720     # what the pages need without scrolling, at 100 %
MIN_FIT = 0.75                     # smaller text than this is hard to read: scroll instead
TITLE_BAR = 32                     # window title bar (100 %), not part of the work area left for the app

_factor = 1.0
_system = 1.0


def dpi_aware() -> None:
    """Sharp text on high-dpi screens (otherwise Windows stretches the window as a bitmap). Windows 8.1+ API,
    falling back to the Vista / 7 one."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)          # system dpi aware
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def work_area(root: tk.Misc) -> tuple[int, int]:
    """Screen size without the taskbar, in real pixels."""
    try:
        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
        r = RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):      # SPI_GETWORKAREA
            return r.right - r.left, r.bottom - r.top
    except Exception:
        pass
    return root.winfo_screenwidth(), root.winfo_screenheight()


def setup(root: tk.Misc, force: float | None = None) -> float:
    """Choose the factor (force: use this one, for tests / screenshots) and set tk scaling. Call before the theme."""
    global _factor, _system
    if not hasattr(root, "_dpi_scale"):                          # Tk starts at the Windows dpi: keep it
        root._dpi_scale = float(root.tk.call("tk", "scaling")) * 72 / 96
    _system = root._dpi_scale
    if force:
        _factor = force
    else:
        w, h = work_area(root)
        fit = min(1.0, w / (DESIGN_W * _system), (h - TITLE_BAR * _system) / (DESIGN_H * _system))
        _factor = _system * max(MIN_FIT, fit)
    root.tk.call("tk", "scaling", _factor * 96 / 72)              # points -> pixels
    return _factor


def factor() -> float:
    return _factor


def px(n: float) -> int:
    """A design size in pixels (at 100 %) -> pixels on this screen."""
    return int(round(n * _factor)) if n >= 0 else -int(round(-n * _factor))


def pad(v):
    """px() for a number or a tuple of paddings."""
    return tuple(px(x) for x in v) if isinstance(v, (tuple, list)) else px(v)


def fit_geometry(win: tk.Misc, w: int, h: int, center_on: tk.Misc | None = None) -> None:
    """Size a window to w x h design pixels, never larger than the screen's work area, centred."""
    sw, sh = work_area(win)
    ww, hh = min(px(w), sw - px(20)), min(px(h), sh - px(TITLE_BAR + 20))
    x, y = max(0, (sw - ww) // 2), max(0, (sh - hh - px(TITLE_BAR)) // 2)
    win.geometry(f"{ww}x{hh}+{x}+{y}")
