"""Application logger -> logs/krishi_soft.log (path from config.toml)."""
from __future__ import annotations

import logging

from krishi_soft.core import paths

_configured = False


def get_logger(name: str = "krishi_soft") -> logging.Logger:
    global _configured
    if not _configured:
        f = paths.app_log_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        h = logging.FileHandler(f, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        root = logging.getLogger("krishi_soft")
        root.addHandler(h)
        root.setLevel(logging.INFO)
        _configured = True
    return logging.getLogger(name)
