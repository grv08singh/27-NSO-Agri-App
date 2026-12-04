"""Krishi-Soft entry point: python app.py  (uses config.toml, or the file named by KRISHI_CONFIG).

The desktop shortcut runs this with pythonw.exe (no console window), so a start-up error is shown
in a message box and written to the log instead of disappearing.
"""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)               # same behaviour from a shortcut or a terminal
sys.path.insert(0, str(Path(__file__).resolve().parent))


def _sharp_on_high_dpi() -> None:
    """Without this, Windows scales the window as a bitmap and text looks blurry."""
    try:
        from krishi_soft.ui.scaling import dpi_aware
        dpi_aware()
    except Exception:
        pass


def _fatal(err: BaseException) -> None:
    text = "".join(traceback.format_exception(err))
    try:
        from krishi_soft.core.log import get_logger
        get_logger().error("Start-up failed:\n%s", text)
    except Exception:
        pass
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Krishi-Soft could not start", f"{type(err).__name__}: {err}\n\nDetails are in logs\\krishi_soft.log")
        root.destroy()
    except Exception:
        print(text, file=sys.stderr)


def main() -> None:
    _sharp_on_high_dpi()
    try:
        from krishi_soft.core import paths
        from krishi_soft.core.log import get_logger
        from krishi_soft.ui.main_window import MainWindow
        get_logger().info("Krishi-Soft started")
        for msg in paths.migrate_renamed_folders():          # output folders renamed in F50
            (get_logger().warning if msg.startswith("WARNING") else get_logger().info)(msg)
        scale = os.environ.get("KRISHI_SCALE")             # optional: force the UI scale (e.g. 0.8)
        app = MainWindow(float(scale) if scale else None)
    except Exception as e:
        _fatal(e)
        return
    app.mainloop()


if __name__ == "__main__":
    main()
