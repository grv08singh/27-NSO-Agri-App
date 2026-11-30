"""How fast the app is on real data (no window shown): opening a state, switching modules, and each module's refresh.
Run it on the REAL 03_Agri_App folder – a small copy hides slow spots (e.g. thousands of corrections). Only reads.

    python tools/timing.py [YEAR] [STATE CODE …]          e.g.  python tools/timing.py 2025-26 10 33
Expect (2026-11, dev PC): open a state 0.03–0.1 s, switch module 0.02–0.2 s, 7. RC7 refresh 0.5–0.8 s.
"""
import os
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import _app  # noqa: E402

_app.setup()
from src.app import window as W  # noqa: E402
from src.app.look import STYLE  # noqa: E402
from src.app.qt import QtWidgets  # noqa: E402

year = sys.argv[1] if len(sys.argv) > 1 else "2025-26"
codes = sys.argv[2:] or None
app = QtWidgets.QApplication([])
app.setStyleSheet(STYLE)
win = W.MainWindow()
win.resize(1600, 900)
win.show()
win.front.b_start.click()
win.year_box.setCurrentText(year)
app.processEvents()
cards = [c for c in win.states.cards if c.has_data and (codes is None or c.code_ in codes)]
if not cards:
    sys.exit(f"no state with a master list for {year}")
for card in cards:
    t = time.perf_counter()
    card.b_open.click()
    app.processEvents()
    print(f"open {win.scope.state:<14} {time.perf_counter() - t:5.2f} s")
    for i in range(win.work.nav.count()):
        t = time.perf_counter()
        win.work.nav.setCurrentRow(i)
        app.processEvents()
        app.processEvents()
        print(f"   module {i + 1} shown          {time.perf_counter() - t:5.2f} s")
    for s in win.steps:
        t = time.perf_counter()
        s.refresh()
        app.processEvents()
        print(f"   {s.number}. {s.title:<22} refresh {time.perf_counter() - t:5.2f} s")
    win.stack.setCurrentWidget(win.states)
    app.processEvents()
