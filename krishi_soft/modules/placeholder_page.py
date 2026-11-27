"""Page shown for modules whose specification is still to come (7, 8, 9)."""
from __future__ import annotations

from tkinter import ttk

from krishi_soft.ui.page_base import ModulePage


def placeholder(title: str, number: int) -> type:
    class _Placeholder(ModulePage):
        pass

    _Placeholder.title = f"Module {number} — {title}"
    _Placeholder.subtitle = "Specification to be provided. This page is a placeholder."
    _Placeholder.__name__ = f"Module{number}Placeholder"
    return _Placeholder
