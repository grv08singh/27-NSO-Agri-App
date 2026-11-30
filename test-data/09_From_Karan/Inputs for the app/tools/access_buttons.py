"""Trace Access form buttons (embedded macros / VBA) and data controls from SaveAsText exports.
usage: python tools/access_buttons.py <export folder> [form-name-substring ...]"""
import glob
import os
import re
import sys

folder = sys.argv[1]
wanted = [w.lower() for w in sys.argv[2:]]
for f in sorted(glob.glob(os.path.join(folder, "form_*.txt"))):
    name = os.path.basename(f)
    if wanted and not any(w in name.lower() for w in wanted):
        continue
    t = open(f, "rb").read().decode("utf-16")
    t = re.sub(r'"\s*\r?\n\s*"', "", t)
    code = ""
    if "CodeBehindForm" in t:
        t, code = t.split("CodeBehindForm", 1)
    rs = re.search(r'RecordSource ="([^"]*)"', t)
    print("=" * 16, name, "| RecordSource:", rs.group(1)[:200] if rs else "-")
    for m in re.finditer(r"Begin (CommandButton|TextBox|ComboBox|Label|ListBox)\b(.*?)(?=\n\s*Begin (?:CommandButton|TextBox|ComboBox|Label|ListBox)\b|\Z)", t, flags=re.S):
        kind, body = m.group(1), m.group(2)
        nm = re.search(r'^\s*Name ="([^"]*)"', body, re.M)
        cap = re.search(r'^\s*Caption ="([^"]*)"', body, re.M)
        cs = re.search(r'^\s*ControlSource ="([^"]*)"', body, re.M)
        rws = re.search(r'^\s*RowSource ="([^"]*)"', body, re.M)
        dv = re.search(r'^\s*DefaultValue ="([^"]*)"', body, re.M)
        acts = re.findall(r'<Action Name=\\"([A-Za-z]+)\\"', body)
        args = re.findall(r'<Argument Name=\\"([A-Za-z]+)\\">([^<]*)<', body)
        if kind == "CommandButton" or acts:
            steps = []
            ai = iter(args)
            print(f"  BUTTON [{nm.group(1) if nm else '?'}] '{cap.group(1) if cap else ''}': {' > '.join(acts)}")
            if args:
                print("      args:", [f"{a}={b}" for a, b in args][:40])
        elif kind in ("TextBox", "ComboBox", "ListBox") and (cs or rws or dv):
            print(f"  {kind} [{nm.group(1) if nm else '?'}]" + (f" = {cs.group(1)}" if cs else "")
                  + (f"  rows: {rws.group(1)[:120]}" if rws else "") + (f"  default: {dv.group(1)}" if dv else ""))
        elif kind == "Label" and cap and len(cap.group(1).strip()) > 2:
            print(f"  label: {cap.group(1)[:140]}")
    if code.strip():
        lines = [l for l in code.splitlines() if l.strip() and not l.strip().startswith(("Attribute", "Option"))]
        print("  CODE:\n    " + "\n    ".join(lines[:80]))
