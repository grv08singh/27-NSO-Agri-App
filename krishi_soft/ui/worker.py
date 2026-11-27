"""Run long jobs on a background thread; results and progress reach widgets only via the Tk main loop."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from typing import Any, Callable

Progress = Callable[[int, int, str], None]


def run_in_thread(root: tk.Misc, job: Callable[[Progress], Any],
                  on_done: Callable[[Any, BaseException | None], None],
                  on_progress: Callable[[int, int, str], None] | None = None) -> None:
    """job(progress) runs on a thread; on_done(result, error) and on_progress run on the Tk thread."""
    q: queue.Queue = queue.Queue()

    def progress(i: int, n: int, text: str) -> None:
        q.put(("progress", (i, n, text)))

    def target() -> None:
        try:
            q.put(("done", (job(progress), None)))
        except BaseException as e:          # reported to the UI, never swallowed
            q.put(("done", (None, e)))

    def poll() -> None:
        try:
            while True:
                kind, payload = q.get_nowait()
                if kind == "progress":
                    if on_progress:
                        on_progress(*payload)
                else:
                    on_done(*payload)
                    return
        except queue.Empty:
            pass
        root.after(100, poll)

    threading.Thread(target=target, daemon=True).start()
    root.after(100, poll)
