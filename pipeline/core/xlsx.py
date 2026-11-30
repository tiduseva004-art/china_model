"""Minimal .xlsx reader on the standard library (zip + XML only).

The project is stdlib-only on purpose; the yearbook tables are .xlsx, so this
module reads just what we need: cell values of the first sheet, resolving
shared strings and inline strings, as {row: {col_letter: value}} or a list of
rows (row number → list of values placed by column letter).
"""
from __future__ import annotations

import re
import zipfile
from xml.etree import ElementTree as ET

_NS = re.compile(r"\{[^}]+\}")
_COL = re.compile(r"([A-Z]+)")


def _local(tag: str) -> str:
    return _NS.sub("", tag)


def _col_index(ref: str) -> int:
    """'BC12' → column index (A=1)."""
    letters = _COL.match(ref).group(1)
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n


def read_first_sheet(path) -> list[list]:
    """First sheet as a list of rows; each row is a list of values (None for blanks),
    padded to the row's widest used column index."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root:
                texts = [t.text or "" for t in si.iter() if _local(t.tag) == "t"]
                shared.append("".join(texts))
        # workbook.xml + rels → first sheet target
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        first = next(el for el in wb.iter() if _local(el.tag) == "sheet")
        rid = next((v for k, v in first.attrib.items() if k.endswith("}id") or k == "id"), None)
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = None
        for rel in rels:
            if rel.attrib.get("Id") == rid:
                target = rel.attrib["Target"]
        target = target.lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        root = ET.fromstring(z.read(target))
        rows: list[list] = []
        for row in root.iter():
            if _local(row.tag) != "row":
                continue
            cells: list = []
            for c in row:
                if _local(c.tag) != "c":
                    continue
                idx = _col_index(c.attrib.get("r", "A1")) - 1
                t = c.attrib.get("t", "n")
                val = None
                if t == "s":
                    v = c.find(".//{*}v")
                    if v is not None and v.text is not None:
                        val = shared[int(v.text)]
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter() if _local(x.tag) == "t")
                else:
                    v = c.find(".//{*}v")
                    if v is not None and v.text is not None:
                        txt = v.text
                        try:
                            val = int(txt) if txt.lstrip("+-").isdigit() else float(txt)
                        except ValueError:
                            val = txt
                while len(cells) <= idx:
                    cells.append(None)
                cells[idx] = val
            rows.append(cells)
        return rows
