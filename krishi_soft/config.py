"""Loads config.toml (folder and file names). Nothing else in the app hard-codes a path.

`get()` returns the active Settings; `use(path)` switches to another config file (tests, other installs).
The environment variable KRISHI_CONFIG, if set, names the config file used at start-up.
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config.toml"


@dataclass(frozen=True)
class Settings:
    base: Path                 # folder containing the config file; relative paths resolve against it
    folders: dict[str, str]
    artifacts: dict[str, str]
    files: dict[str, str]
    imports: dict[str, list[str]]
    renamed: dict[str, str]    # [artifacts_renamed]: earlier artifact folder name -> [artifacts] key

    def folder(self, key: str) -> Path:
        p = Path(self.folders[key])
        return p if p.is_absolute() else self.base / p


def load(path: Path | str) -> Settings:
    path = Path(path).resolve()
    with open(path, "rb") as fh:
        data = tomllib.load(fh)
    return Settings(base=path.parent, folders=data["folders"], artifacts=data["artifacts"],
                    files=data["files"], imports=data.get("import", {}),
                    renamed=data.get("artifacts_renamed", {}))


_active: Settings | None = None


def get() -> Settings:
    global _active
    if _active is None:
        _active = load(os.environ.get("KRISHI_CONFIG") or DEFAULT_CONFIG)
    return _active


def use(path: Path | str) -> Settings:
    """Switch the active configuration (returns it)."""
    global _active
    _active = load(path)
    return _active
