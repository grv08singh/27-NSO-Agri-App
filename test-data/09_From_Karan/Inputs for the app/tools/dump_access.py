"""Dump an Access file (.mdb / .accdb): its tables (row count, columns), queries (SQL), forms and reports. Read only –
it works on a copy in tools/_out/copies/. Needs the Access ODBC driver (pyodbc) and, for queries, DAO (pywin32).

    python tools/dump_access.py "../01_estimate_files/ASSOFTWARE/ESTIMATE.accdb"
    -> tools/_out/access/<name>.txt
"""
import sys

import pyodbc

import _app

src = sys.argv[1]
db = _app.copy_of(src)
lines = [f"##### {src}"]
con = pyodbc.connect(r"DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=" + str(db) + ";ReadOnly=1", readonly=True)
cur = con.cursor()
for name in sorted(t.table_name for t in cur.tables(tableType="TABLE")):
    try:
        cur.execute(f"SELECT TOP 1 * FROM [{name}]")
        cols = [d[0] for d in cur.description]
        n = cur.execute(f"SELECT COUNT(*) FROM [{name}]").fetchone()[0]
        lines.append(f"TABLE {name} | rows {n} | {', '.join(cols)}")
    except Exception as e:                                       # noqa: BLE001 – a locked / linked table
        lines.append(f"TABLE {name} | ERROR {e}")
con.close()
try:
    import win32com.client
    dao = win32com.client.Dispatch("DAO.DBEngine.120").OpenDatabase(str(db), False, True)
    for q in dao.QueryDefs:
        if not q.Name.startswith("~"):
            lines.append(f"== QUERY [{q.Name}] type {q.Type}\n{q.SQL.strip()}\n")
    for kind in ("Forms", "Reports"):
        docs = dao.Containers(kind).Documents
        lines += [f"{kind[:-1].upper()} {docs(i).Name}" for i in range(docs.Count)]
    dao.Close()
except Exception as e:                                           # noqa: BLE001
    lines.append(f"DAO ERROR {e}")
target = _app.out("access") / f"{db.stem}.txt"
target.write_text("\n".join(lines), encoding="utf-8")
print(target, f"({len(lines)} lines)")
