"""Shared by the tools: find the app folder (03_Agri_App), make its code importable as `src`, and give an output
folder for tool results (tools/_out/, not kept in git). Every tool runs from anywhere: python tools/<tool>.py …"""
import os
import shutil
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent          # 03_Agri_App
REPO = APP.parent                                     # the repository root (01_estimate_files, 06_RC_Cleaning.zip …)
OUT = APP / "tools" / "_out"


def setup(app: str | os.PathLike | None = None) -> Path:
    """Import the app's code as `src` (bootstrap) from APP, or from another copy of 03_Agri_App given as `app`
    (use a COPY for anything that writes). Returns the app folder; the working folder becomes it."""
    root = Path(app).resolve() if app else APP
    sys.path.insert(0, str(root))
    os.chdir(root)
    sys.stdout.reconfigure(encoding="utf-8")
    import bootstrap
    bootstrap.setup()
    return root


def out(*parts: str) -> Path:
    """A folder under tools/_out/ (made if missing)."""
    p = OUT.joinpath(*parts)
    p.mkdir(parents=True, exist_ok=True)
    return p


def copy_of(path: str | os.PathLike) -> Path:
    """A copy of an old Access / Excel file in tools/_out/copies/ – old files are opened only as copies (Access
    changes a file just by opening it)."""
    src = Path(path)
    dst = out("copies") / src.name
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        shutil.copy2(src, dst)
    return dst
