"""Screenshots of every page at a given window size, and each page's minimum width – to check that nothing is cut
off or overlaps on small screens (the app's minimum: 900 x 600 at Windows scaling 125 %). No window is shown; only
reads data.

    set QT_SCALE_FACTOR=1.25
    python tools/screenshots.py 900 600 [YEAR] [STATE CODE]     -> tools/_out/screenshots/<w>x<h>/*.png
"""
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
import _app  # noqa: E402

_app.setup()
from src.app import window as W  # noqa: E402
from src.app.look import STYLE  # noqa: E402
from src.app.qt import QtWidgets  # noqa: E402

w, h = int(sys.argv[1]), int(sys.argv[2])
year = sys.argv[3] if len(sys.argv) > 3 else "2025-26"
code = sys.argv[4] if len(sys.argv) > 4 else None
out = _app.out("screenshots", f"{w}x{h}")
app = QtWidgets.QApplication([])
app.setStyleSheet(STYLE)
win = W.MainWindow()
win.resize(w, h)
win.show()
app.processEvents()
win.grab().save(str(out / "0_front.png"))
win.front.b_start.click()
win.year_box.setCurrentText(year)
app.processEvents()
win.grab().save(str(out / "0_states.png"))
card = next((c for c in win.states.cards if c.has_data and (code is None or c.code_ == code)), None)
if card is None:
    sys.exit(f"no state with a master list for {year}")
card.b_open.click()
app.processEvents()
for i in range(win.work.nav.count()):
    win.work.nav.setCurrentRow(i)
    app.processEvents()
    app.processEvents()
    page = win.work.pages.currentWidget()
    name = f"{i + 1}_{getattr(page, 'title', '') or 'page'}".replace(" ", "_")
    win.grab().save(str(out / f"{name}.png"))
    print(f"{name:<24} page min width {page.minimumSizeHint().width():>5}  window {win.width()}x{win.height()}")
print("screenshots in", out)
