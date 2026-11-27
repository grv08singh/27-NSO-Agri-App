"""Fill the Schedule 2.0 Word form (resources/as20.docx) for one schedule.

Ported from test-data/06_Schedule_Print_Copy/c03_viewschedule.py (KrishiSoft_V0.1). Every value cell of the
template holds one placeholder:

  #NAME           a Master List column (#STATENAME, #DISTRICT, #YEAR, #PRTID …) or, by the same name,
                  a column of Block 1 / 2 / 10 / 12 (#TEHSIL, #CULTNAME, #REMARKS, #SUPVNAME …)
  #A1 … #A10      sample / season / crop header (Master List)
  #<L><c>.<r>     block L, its c-th data column, row (SRL) r — e.g. #R2.1 = Block 3, DIMLENGTH, SRL 1
  #M<c>.<code>    Block 5p3 (several harvests): row = item code, 12 count/weight columns
  #MD.<code>      Block 5p3 harvest date of that item code

Changes from c03: template path comes from config.toml; the Word/PDF batch (win32com) is not ported.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pandas as pd
from lxml import etree

from krishi_soft.core import paths

BLANK = ""
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
TOKEN = re.compile(r"#[A-Za-z][A-Za-z0-9_.]*")

CODED = {
    "R": ("Sch20Block3", ["UNITLENGTH", "DIMLENGTH", "UNITBREADTH", "DIMBREADTH", "COORDLENGTH", "COORDBREADTH"]),
    "P": ("Sch20Block3p1", ["TREES", "R1", "R2", "R3", "R4", "R5"]),
    "S": ("Sch20Block4", ["MSTK", "MSTKTYP", "RECT"]),
    "T": ("Sch20Block5p1", ["DTORIGINAL", "DTACTUAL", "DTTHRESHING", "DTWEIGH", "SHAPE", "PRODDESC",
                            "WEIGHT", "NETWEIGHT", "MISTAKE", "RECTI", "TOTPICK"]),
    "U": ("Sch20Block5p2", ["IFMISSED", "DTPICK", "WEIGHT", "FRUITS", "FRUITWEIGHT", "STALKWEIGHT"]),
    "V": ("Sch20Block6", ["EQUIP", "EQUIPSTATUS", "BALANCE", "BALANCESTATUS", "WEIGHT", "PEGS"]),
    "W": ("Sch20Block7", ["DESPLANNED", "ARRANGEMENTS", "DTHARVEST", "PRODDESC", "WEIGHT", "PRODAVL", "WEIGHTSUPER"]),
    "X": ("Sch20Block8P1", ["SEEDTYPE", "NAMESTRAIN", "RATEOFAPP", "IFAPPLIED", "IRRIGATIONS", "IRRISOURCE",
                            "SPECIFYIRRISOURCE"]),
    "Q": ("Sch20Block8P2", ["FERTAPPLIED", "FERTNAME1", "FERTNAME2", "FERTNAME3", "FERTQT1", "FERTQT2", "FERTQT3",
                            "FERTRATEN", "FERTRATEP", "FERTRATEK", "MANRAPPLIED", "MANRCODE", "SPECIFYMANRCODE",
                            "PESTAPPLIED", "PESTMEASURE"]),
    "Y": ("Sch20Block9P1", ["CROPDENSITY", "CROPMATURITY", "CROPCOND", "AFF"]),
    "Z": ("Sch20Block9P2", ["AREA", "FIELDMERGE", "CROPNAME", "PROVINF1", "PCNTFORM1", "PROVINSUPER", "PCNTSUPER"]),
    "L": ("Sch20Block10", ["L1", "L2"]),
}
M_BLOCK = ("Sch20Block5p3", ["NUM1", "WT1", "NUM2", "WT2", "NUM3", "WT3", "NUM4", "WT4", "NUM5", "WT5",
                             "TNUM", "TWT"])
HEADER = {"A1": "HSAMPLENAME", "A2": "SAMPLENAME", "A3": "SAMPLE", "A4": "EXPT", "A5": "HSEASONNAME",
          "A6": "SEASONNAME", "A7": "SEASONCODE", "A8": "HCROPNAME", "A9": "CROPNAME", "A10": "CROPCODE"}
MASTER_NAMED = {"YEAR", "STATE", "STATENAME", "HSTATENAME", "DISTRICT", "DISTRICTNAME", "HDISTRICTNAME", "SELORDER"}
NAMED_BLOCKS = ["Sch20Block1", "Sch20Block2", "Sch20Block10", "Sch20Block12"]

FORMATS = {
    ("Sch20Block2", "SURVAREA"): "{:.2f}", ("Sch20Block2", "CROPAREA"): "{:.2f}",
    ("Sch20Block5p1", "WEIGHT"): "{:.3f}",
    ("Sch20Block8P1", "RATEOFAPP"): "int",
    **{("Sch20Block8P2", c): "int" for c in ("FERTQT1", "FERTQT2", "FERTQT3", "FERTRATEN", "FERTRATEP", "FERTRATEK")},
    ("Sch20Block9P2", "PCNTFORM1"): "int", ("Sch20Block9P2", "PCNTSUPER"): "int",
}


def prtid(m: dict) -> str:
    """Printed schedule id, e.g. C3BR31PADDY_ HY_IR0112020-21."""
    return (("C" if m.get("SAMPLE") == "1" else "S") + m.get("SEASONCODE", "") + m.get("SHORTSTATE", "")
            + m.get("DISTRICT", "") + m.get("CROPNAME", "") + m.get("SELORDER", "") + m.get("EXPT", "")
            + m.get("YEAR", ""))


def _fmt(table: str | None, col: str, value) -> str:
    value = "" if value is None else str(value)
    if value.strip() == "":
        return BLANK
    f = FORMATS.get((table, col))
    if f:
        try:
            num = float(value)
        except ValueError:
            return value.rstrip()
        if f == "int":
            return str(int(num)) if num.is_integer() else value.strip()
        return f.format(num)
    return value.rstrip()


def _rows(df: pd.DataFrame | None, key: str = "SRL") -> dict[str, dict]:
    if df is None or df.empty or key not in df.columns:
        return {}
    out = {}
    for rec in df.to_dict("records"):
        k = str(rec.get(key, "") or "")
        if k.endswith(".0"):
            k = k[:-2]
        out[k] = rec
    return out


def _first(df: pd.DataFrame | None) -> dict:
    return df.iloc[0].to_dict() if df is not None and not df.empty else {}


def _placeholder_paragraphs(root):
    """(token, text elements) for every paragraph whose whole text is one placeholder (Word may split it)."""
    for p in root.iter(W + "p"):
        ts = list(p.iter(W + "t"))
        text = "".join(t.text or "" for t in ts).strip()
        if ts and TOKEN.fullmatch(text):
            yield text, ts


_TOKENS: dict[Path, list[str]] = {}


def template_tokens(template: Path) -> list[str]:
    if template not in _TOKENS:
        root = etree.fromstring(zipfile.ZipFile(template).read("word/document.xml"))
        _TOKENS[template] = sorted({tok for tok, _ in _placeholder_paragraphs(root)})
    return _TOKENS[template]


def build_values(master: dict, blocks: dict[str, pd.DataFrame], template: Path) -> dict[str, str]:
    """Value for every placeholder in the template (without the '#')."""
    master = {k: ("" if v is None else str(v)) for k, v in master.items()}
    if not master.get("PRTID"):
        master["PRTID"] = prtid(master)
    single = {t: _first(blocks.get(t)) for t in NAMED_BLOCKS}
    by_srl = {t: _rows(blocks.get(t)) for t, _ in CODED.values()}
    m_rows = _rows(blocks.get(M_BLOCK[0]))
    values: dict[str, str] = {}
    for token in template_tokens(template):
        name = token[1:]
        if name in HEADER:
            values[name] = master.get(HEADER[name], "") or BLANK
        elif name == "PRTID" or name in MASTER_NAMED:
            values[name] = master.get(name) or BLANK
        elif m := re.fullmatch(r"([A-Z])(\d+)(?:\.(\d+))?", name):
            letter, col_no, row = m.group(1), int(m.group(2)), m.group(3) or ""
            if letter == "M":
                col = M_BLOCK[1][col_no - 1]
                values[name] = _fmt(M_BLOCK[0], col, m_rows.get(row, {}).get(col))
            elif letter in CODED:
                table, cols = CODED[letter]
                rec = by_srl[table].get(row, {}) if row else _first(blocks.get(table))
                values[name] = _fmt(table, cols[col_no - 1], rec.get(cols[col_no - 1]))
            else:
                values[name] = BLANK
        elif m := re.fullmatch(r"MD\.(\d+)", name):
            values[name] = _fmt(M_BLOCK[0], "DTHARVEST", m_rows.get(m.group(1), {}).get("DTHARVEST"))
        else:
            table = next((t for t in NAMED_BLOCKS if name in single[t]), None)
            values[name] = _fmt(table, name, single[table].get(name)) if table else BLANK
    return values


def fill_document(values: dict[str, str], template: Path, out_path: Path) -> Path:
    """Write a copy of the template with every placeholder replaced."""
    with zipfile.ZipFile(template) as zin:
        infos = zin.infolist()
        parts = {i.filename: zin.read(i.filename) for i in infos}
    root = etree.fromstring(parts["word/document.xml"])
    for token, ts in list(_placeholder_paragraphs(root)):
        if token[1:] not in values:
            continue
        for extra in ts[1:]:
            extra.text = ""
        t = ts[0]
        lines = values[token[1:]].replace("\r\n", "\n").replace("\r", "\n").split("\n")
        t.text = lines[0]
        t.set(XML_SPACE, "preserve")
        anchor = t
        for line in lines[1:]:
            br = etree.Element(W + "br")
            anchor.addnext(br)
            nt = etree.Element(W + "t")
            nt.text = line
            nt.set(XML_SPACE, "preserve")
            br.addnext(nt)
            anchor = nt
    parts["word/document.xml"] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in infos:
            zout.writestr(info, parts[info.filename])
    tmp.replace(out_path)
    return out_path


def make_docx(ml_row: dict, blocks: dict[str, pd.DataFrame], out_path: Path) -> Path:
    template = paths.schedule_template()
    if not template.exists():
        raise FileNotFoundError(f"Schedule template not found: {template}")
    values = build_values(ml_row, {t: df.reset_index(drop=True) for t, df in blocks.items()}, template)
    return fill_document(values, template, out_path)
