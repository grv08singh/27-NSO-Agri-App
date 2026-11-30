r"""Compare the engine's RC-7 Y-tables (components/c08_annexures.py y1 … y13) with the values the office's OLD
annexure workbooks calculated – one report folder of the old set (e.g. Old\Annexure\BIHAR(K24)Hindi), which holds
`CY State Details & Capital-N.xlsx` (sheets RC-7, Crops), `RC-7 Tables CYS-1/2.xlsx` and `7RC-7 TY-series.xlsx`.
The old folder is not in the repository (ask the project owner). The workbooks are only read.

    python tools/check_ytables_vs_old.py "D:\…\Old\Annexure\BIHAR(K24)Hindi"
Last result (2026-11, Bihar 2024-25): K24 1,464 cells – 2 differences, R24 1,830 cells – 1; all are the old Excel's own
slips: Y-7 second crop's %SE (it uses the first crop's yields), Y-10 post-harvest "% with fertilizer" (wrong column).
"""
import os
import re
import sys
import warnings

import openpyxl
from openpyxl.utils import column_index_from_string as ci

import _app

warnings.filterwarnings("ignore")
folder = os.path.abspath(sys.argv[1])
_app.setup()
from src.components import c08_annexures as A  # noqa: E402

cy_book = os.path.join(folder, "CY State Details & Capital-N.xlsx")
rows = A.read_rc7_file(cy_book)
crops = openpyxl.load_workbook(cy_book, read_only=True, data_only=True)["Crops"]
cv = [list(r) for r in crops.iter_rows(min_row=1, max_row=25, max_col=4, values_only=True)]
s1, s2 = str(int(cv[4][1])), str(int(cv[4][3]))
names = {}
for r in cv[6:25]:
    for (n, c), s in (((r[0], r[1]), s1), ((r[2], r[3]), s2)):
        if c not in (None, "", 0):
            names[(s, f"{int(c):02d}")] = str(n)
seasons = [(s1, str(cv[4][0]).title()), (s2, str(cv[4][2]).title())]
rep = A.from_rows("CY", rows, seasons, names)
print(f"{len(rows)} RC-7 rows; seasons {seasons}; crops {[(k, v) for k, v in names.items()]}")


def cell_num(v):
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


bad = total = 0


def compare(tag, ours, old_rows, cols):
    """ours: list of value lists; old_rows: list of value lists (same order)."""
    global bad, total
    nb = 0
    for i, (a, b) in enumerate(zip(ours, old_rows)):
        for j, (x, y) in enumerate(zip(a, b)):
            xn, yn = cell_num(x), cell_num(y)
            if xn is None and yn is None:
                continue
            total += 1
            if (xn or 0) == 0 and (yn or 0) == 0:
                continue
            if xn is None or yn is None or abs(xn - yn) > max(0.011, abs(yn) * 1e-6):
                nb += 1
                if nb <= 6:
                    print(f"   {tag} row {i} col {cols[j]}: ours {x!r} old {y!r}")
    bad += nb
    print(f"{tag}: {'OK' if nb == 0 else f'{nb} differences'} ({len(ours)} rows)")


def old_block(ws, r0, n, c0, c1):
    out = []
    for r in ws.iter_rows(min_row=r0, max_row=r0 + n - 1, min_col=ci(c0), max_col=ci(c1), values_only=True):
        out.append(list(r))
    return out


def ours_vals(df):
    d = df[df["_kind"] != "total"].drop(columns=["_kind"])
    return d


SPEC = {  # table: (sheet, first row, central cols, state cols)
    "Y-1": ("Table-Y1(o)", 7, ("B", "G"), ("J", "O")),
    "Y-2": ("Table-Y2(o)", 6, ("B", "P"), None),
    "Y-3": ("Table-Y3(o)", 7, ("B", "N"), None),
    "Y-4": ("Table-Y4(o)", 7, ("B", "P"), None),
    "Y-5": ("Table-Y5(o)", 9, ("B", "S"), None),
    "Y-7": ("Table-Y7(o)", 6, ("B", "F"), None),
    "Y-12": ("Table-Y12(o)", 9, ("B", "T"), None),
    "Y-13": ("Table-Y13(o)", 7, ("B", "G"), None),
}
for si, (s, sn) in enumerate(seasons, 1):
    book = openpyxl.load_workbook(os.path.join(folder, f"RC-7 Tables CYS-{si}.xlsx"), read_only=True, data_only=True)
    crop_list = [c for c, _ in rep.crops(s)]
    old_order = [k[1] for k in names if k[0] == s]
    print(f"\n== Season {sn}: our crops {crop_list}, old crops {old_order}")
    for t, (sheet, r0, cen, sta) in SPEC.items():
        for smp, cols in (("1", cen), ("2", sta)):
            if cols is None:
                continue
            df = A.y_table(rep, t, s, smp)
            d = ours_vals(df)
            ours, old = [], []
            ws = book[sheet]
            ob = old_block(ws, r0, 15, "A", cols[1])
            for row in d.itertuples(index=False):
                code = re.search(r"\((\d+)\)", row[0]).group(1)
                hit = next((o for o in ob if o[0] and re.search(rf"\({int(code)}\)", str(o[0]))), None)
                if hit is None:
                    print(f"   {t}: crop {code} not in the old table")
                    continue
                ours.append(list(row[1:]))
                old.append(hit[ci(cols[0]) - 1:])
            compare(f"{t} {sn} {'Central' if smp == '1' else 'State'}", ours, old, list(d.columns[1:]))
    # Y-6: 4 rows per crop
    df = A.y_table(rep, "Y-6", s, "1")
    d = df[df["_kind"] != "total"].drop(columns=["_kind"])
    ws = book["Table-Y6(o)"]
    ob = old_block(ws, 8, 60, "A", "P")
    ours, old = [], []
    for k, c in enumerate(crop_list):
        idx = next((i for i, o in enumerate(old_order) if o == c), None)
        if idx is None:
            continue
        for e in range(4):
            ours.append(list(d.iloc[k * 4 + e, 2:]))
            old.append(ob[idx * 4 + e][3:])
    compare(f"Y-6 {sn} Central", ours, old, list(d.columns[2:]))
    # Y-11: blocks of 37 rows per crop (classes 7..29, total 30, mean 31)
    df = A.y_table(rep, "Y-11", s, "1").drop(columns=["_kind"])
    ws = book["Table-Y11(o)"]
    ours, old = [], []
    per = len(A.CLASSES) + 4                          # heading, classes, total, mean, standard deviation
    for k, c in enumerate(crop_list):
        idx = next((i for i, o in enumerate(old_order) if o == c), None)
        if idx is None:
            continue
        blk = df.iloc[k * per + 1: k * per + per]
        ob = old_block(ws, 7 + idx * 37, per - 1, "A", "F")
        for a, b in zip(blk.itertuples(index=False), ob):
            ours.append(list(a[1:]))
            old.append(list(b[1:]))
    compare(f"Y-11 {sn} Central", ours, old, list(df.columns[1:]))

# Y-8, Y-9, Y-10 (TY-series, season I and II, Central)
ty = openpyxl.load_workbook(os.path.join(folder, "7RC-7 TY-series.xlsx"), read_only=True, data_only=True)
for si, (s, sn) in enumerate(seasons, 1):
    tag = "I" if si == 1 else "II"
    old_order = [k[1] for k in names if k[0] == s]
    for t, sheet, c0, c1 in (("Y-8", f"Table Y-8({tag})", "C", "U"), ("Y-9", f"Table Y-9({tag})", "C", "AB")):
        d = A.y_table(rep, t, s, "1").drop(columns=["_kind"])
        ob = old_block(ty[sheet], 10, 15, "B", c1)
        ours, old = [], []
        for row in d.itertuples(index=False):
            code = re.search(r"\((\d+)\)", row[0]).group(1)
            hit = next((o for o in ob if o[0] and re.search(rf"\({int(code)}\)", str(o[0]))), None)
            if hit:
                ours.append(list(row[1:]))
                old.append(hit[ci(c0) - ci("B"):])
        compare(f"{t} {sn} Central", ours, old, list(d.columns[1:]))
    d = A.y_table(rep, "Y-10", s, "1").drop(columns=["_kind"])
    ob = old_block(ty[f"Table Y-10({tag})"], 10, 60, "B", "N")
    ours, old = [], []
    crop_list = [c for c, _ in rep.crops(s) if c != "99"]
    for k, c in enumerate(crop_list):
        idx = old_order.index(c)
        ours += [list(r[2:]) for r in d.iloc[k * 4:k * 4 + 4].itertuples(index=False)]
        old += [list(o[3:]) for o in ob[idx * 4:idx * 4 + 4]]
    compare(f"Y-10 {sn} Central", ours, old, list(d.columns[2:]))

print(f"\nTOTAL: {total} cells compared, {bad} differences")
