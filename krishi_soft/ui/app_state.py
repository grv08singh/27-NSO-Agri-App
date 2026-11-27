"""Shared UI state: selected Year and State, with change listeners."""
from __future__ import annotations

from typing import Callable


class AppState:
    def __init__(self) -> None:
        self.year: str = ""
        self.state: str = ""
        self._listeners: list[Callable[[], None]] = []

    def subscribe(self, fn: Callable[[], None]) -> None:
        self._listeners.append(fn)

    def set(self, year: str | None = None, state: str | None = None) -> None:
        changed = False
        if year is not None and year != self.year:
            self.year, changed = year, True
        if state is not None and state != self.state:
            self.state, changed = state, True
        if changed:
            for fn in list(self._listeners):
                fn()

    @property
    def ready(self) -> bool:
        return bool(self.year and self.state)
