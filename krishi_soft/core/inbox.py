"""Input drop folders (Import_MasterList, Import_Schedules): the files waiting there, and moving the imported ones
into the folder's processed sub-folder so the same file is not imported again (README §8 F37).

A moved file keeps its path below the drop folder: <drop>/<processed>/<YYYY-MM-DD_HHMMSS>/<sub-folders>/<file>.
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from krishi_soft.core import paths


def waiting(root: Path, patterns: list[str]) -> list[Path]:
    """Files in root (any depth) matching patterns, without Office lock files (~$...) and without the processed
    sub-folder."""
    if not root.exists():
        return []
    done = paths.processed_dir(root)
    files = {f for pat in patterns for f in root.rglob(pat)}
    return sorted(f for f in files if f.is_file() and not f.name.startswith("~$") and done not in f.parents)


def move_processed(files: list[Path], root: Path, when: datetime | None = None) -> tuple[list[Path], list[str]]:
    """Move files (below root) to root/<processed>/<when>/; returns (new paths, problems). A file that cannot be
    moved (open in Excel / Access) stays where it is and is named in problems."""
    target = paths.processed_dir(root) / f"{when or datetime.now():%Y-%m-%d_%H%M%S}"
    moved, problems = [], []
    for f in files:
        rel = f.relative_to(root)
        dest = target / rel
        k = 1
        while dest.exists():                                   # same name twice in one second
            dest = target / rel.with_name(f"{rel.stem}_{k}{rel.suffix}")
            k += 1
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(dest))
            moved.append(dest)
        except OSError as e:
            problems.append(f"{rel}: not moved to {paths.processed_dir(root).name} ({e}) — move or delete it by hand")
    return moved, problems
