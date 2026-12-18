#!/usr/bin/env python3
"""Check that the task tracker spreadsheet opens and has what Claude relies on.

An .xlsx file is really a zip folder of XML files, so Python's standard
library can read it without installing anything:
  xl/workbook.xml          the list of sheets
  xl/sharedStrings.xml     the text used in the cells
  xl/worksheets/sheetN.xml the cells of each sheet

It checks that the file opens, that there is a sheet called "Plan", and that
its header row has the columns "Status" and "Done on".

Usage: python3 scripts/checks/check_tracker.py [private_ai_cluster_tracker.xlsx]
"""

import re
import sys
import zipfile
import xml.etree.ElementTree as ET

NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}
NEEDED_COLUMNS = ("Status", "Done on")


def cell_text(cell, shared):
    kind = cell.get("t")
    if kind == "s":
        return shared[int(cell.find("m:v", NS).text)] or ""
    if kind == "inlineStr":
        return "".join(t.text or "" for t in cell.iter(f"{{{NS['m']}}}t"))
    v = cell.find("m:v", NS)
    return (v.text or "") if v is not None else ""


def main(path):
    try:
        z = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as e:
        print(f"{path}: cannot open it as a spreadsheet: {e}")
        return 1
    with z:
        book = ET.fromstring(z.read("xl/workbook.xml"))
        sheets = {s.get("name"): s.get(f"{{{NS['r']}}}id")
                  for s in book.iter(f"{{{NS['m']}}}sheet")}
        print(f"Sheets: {', '.join(sheets)}")
        if "Plan" not in sheets:
            print(f"{path}: there is no sheet called 'Plan'")
            return 1
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels.iter(f"{{{NS['rel']}}}Relationship")
                      if r.get("Id") == sheets["Plan"])
        target = re.sub(r"^/?(xl/)?", "xl/", target)
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{{{NS['m']}}}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        rows = ET.fromstring(z.read(target)).iter(f"{{{NS['m']}}}row")
        # The header is the first row that names any of the needed columns.
        for row in rows:
            texts = [cell_text(c, shared).strip() for c in row.iter(f"{{{NS['m']}}}c")]
            if any(t in NEEDED_COLUMNS for t in texts):
                missing = [c for c in NEEDED_COLUMNS if c not in texts]
                if missing:
                    print(f"{path}: 'Plan' has no column {', '.join(missing)}")
                    return 1
                print(f"'Plan' columns: {', '.join(t for t in texts if t)}")
                return 0
    print(f"{path}: no header row with {' and '.join(NEEDED_COLUMNS)} in 'Plan'")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "private_ai_cluster_tracker.xlsx"))
