"""Summarise Access SaveAsText exports: record source, captions, control sources, events, VBA code.
usage: python tools/access_summary.py <export folder>"""
import os
import re
import sys

folder = sys.argv[1]


def read(path):
    raw = open(path, "rb").read()
    for enc in ("utf-16", "utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


for name in sorted(os.listdir(folder)):
    text = read(os.path.join(folder, name))
    print("=" * 20, name)
    if name.startswith(("module_", "macro_")):
        print(text.strip()[:3000])
        continue
    code = ""
    if "CodeBehindForm" in text:
        text, code = text.split("CodeBehindForm", 1)
    for key in ("RecordSource", "Caption", "ControlSource", "RowSource", "OnClick", "OnOpen", "OnLoad",
                "AfterUpdate", "DefaultValue", "ValidationRule", "Name"):
        vals = re.findall(rf'^\s*{key}\s*=\s*"?(.*?)"?\s*$', text, flags=re.M)
        vals = [v for v in vals if v and not v.startswith("0x") and v != "[Event Procedure]" or key.startswith("On")]
        if vals and key != "Name":
            uniq = list(dict.fromkeys(vals))
            print(f"  {key}: {uniq[:40]}")
    if code.strip():
        lines = [l for l in code.splitlines() if l.strip() and not l.strip().startswith(("Attribute", "Option"))]
        print("  CODE:")
        print("    " + "\n    ".join(lines[:120]))
