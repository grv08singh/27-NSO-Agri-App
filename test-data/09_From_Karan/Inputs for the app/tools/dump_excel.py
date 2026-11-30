"""Dump every sheet of .xls / .xlsx files (values + formulas for xlsx) to a UTF-8 text file. Read only.
usage: python tools/dump_excel.py <out.txt> <file> [<file> ...]"""
import sys

import openpyxl
import xlrd

out = open(sys.argv[1], "w", encoding="utf-8")
for path in sys.argv[2:]:
    out.write(f"\n\n######## {path}\n")
    if path.lower().endswith(".xls"):
        b = xlrd.open_workbook(path)
        for sh in b.sheets():
            out.write(f"\n==== sheet [{sh.name}] {sh.nrows} x {sh.ncols}\n")
            for r in range(sh.nrows):
                cells = []
                for c in range(sh.ncols):
                    v = sh.cell_value(r, c)
                    if str(v).strip() != "":
                        cells.append(f"{xlrd.colname(c)}{r + 1}={v!r}")
                if cells:
                    out.write("  " + " | ".join(cells) + "\n")
    else:
        wf = openpyxl.load_workbook(path, data_only=False)
        wv = openpyxl.load_workbook(path, data_only=True)
        for sh in wf.worksheets:
            sv = wv[sh.title]
            out.write(f"\n==== sheet [{sh.title}] {sh.max_row} x {sh.max_column}\n")
            for row in sh.iter_rows():
                cells = []
                for c in row:
                    if c.value is None or str(c.value).strip() == "":
                        continue
                    val = sv[c.coordinate].value
                    if isinstance(c.value, str) and c.value.startswith("="):
                        cells.append(f"{c.coordinate}={c.value} -> {val!r}")
                    else:
                        cells.append(f"{c.coordinate}={c.value!r}")
                if cells:
                    out.write("  " + " | ".join(cells) + "\n")
out.close()
print("ok")
