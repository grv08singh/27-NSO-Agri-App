"""Keep the Claude Code sessions of this project inside the repository, so they can be resumed on another computer.

Claude Code itself only reads sessions from <user>/.claude/projects/<project path with every non-letter/digit as
'-'>/<session id>.jsonl. This tool copies them to and from <repo>/.claude-sessions/<session id>.jsonl.gz:

  python tools/claude_sessions.py save       Stop hook (.claude/settings.json): reads the hook's JSON on stdin and
                                             saves that session's transcript (only when it changed)
  python tools/claude_sessions.py save-all   save every session of this project from this computer
  python tools/claude_sessions.py restore    after `git pull` on another computer: put the saved sessions where
                                             Claude Code looks, then `claude --resume <session id>`
  python tools/claude_sessions.py list       the saved sessions (id, size, last saved)

Standard library only. The store is gzip-compressed (a long session is tens of MB as plain text).
"""
from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / ".claude-sessions"


def claude_project_dir() -> Path:
    """Where Claude Code keeps this project's sessions on this computer."""
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return base / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(ROOT))


def save(transcript: Path) -> Path | None:
    """<session>.jsonl -> .claude-sessions/<session>.jsonl.gz, written atomically; skipped when up to date."""
    transcript = Path(transcript)
    if not transcript.is_file() or transcript.suffix != ".jsonl":
        return None
    dst = STORE / f"{transcript.name}.gz"
    if dst.exists() and dst.stat().st_mtime >= transcript.stat().st_mtime:
        return dst
    STORE.mkdir(exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    with open(transcript, "rb") as src, gzip.open(tmp, "wb", compresslevel=6) as out:
        shutil.copyfileobj(src, out)
    os.replace(tmp, dst)
    return dst


def save_from_hook() -> None:
    data = json.load(sys.stdin)
    if data.get("transcript_path"):
        save(Path(data["transcript_path"]))


def save_all() -> list[Path]:
    return [p for p in (save(t) for t in sorted(claude_project_dir().glob("*.jsonl"))) if p]


def restore() -> list[str]:
    """.claude-sessions/*.jsonl.gz -> this computer's Claude Code folder (a newer local copy is kept)."""
    target_dir = claude_project_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    done = []
    for gz in sorted(STORE.glob("*.jsonl.gz")):
        target = target_dir / gz.name[:-3]
        if target.exists() and target.stat().st_mtime >= gz.stat().st_mtime:
            continue
        tmp = target.with_name(target.name + ".tmp")
        with gzip.open(gz, "rb") as src, open(tmp, "wb") as out:
            shutil.copyfileobj(src, out)
        os.replace(tmp, target)
        done.append(target.stem)
    return done


def listing() -> list[str]:
    return [f"{gz.name[:-9]}  {gz.stat().st_size / 1e6:6.1f} MB  saved "
            f"{datetime.fromtimestamp(gz.stat().st_mtime):%Y-%m-%d %H:%M}" for gz in sorted(STORE.glob("*.jsonl.gz"))]


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "list"
    if cmd == "save":
        save_from_hook()
    elif cmd == "save-all":
        for p in save_all():
            print("saved", p.name)
    elif cmd == "restore":
        ids = restore()
        print(f"Claude Code folder: {claude_project_dir()}")
        print("restored: " + (", ".join(ids) if ids else "nothing new"))
        for line in listing():
            print("  " + line)
        print("resume with:  claude --resume <session id>")
    elif cmd == "list":
        print("\n".join(listing()) or "no saved sessions")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
