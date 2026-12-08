"""Semester course offerings (개설강좌일람표) exported from the PNU student system.

PNU publishes the list of courses actually offered each semester in the student system
(학생지원시스템 → 수업 → 대학원수강편람). The page needs a browser session, so the list
is exported once per semester as an Excel file and placed in data/offerings/.
Each file covers one major; its first cell holds the major name, e.g. "AI전공(59511B)".

This is structured data, so it is read directly by Python - no PDF parsing, no LLM -
and every course, professor and time shown to the student comes from this table.
"""

import csv
import re
from pathlib import Path

from src.config import OFFERINGS_DIR, TARGET_SEMESTER

CODE_RE = re.compile(r"^[A-Z]{2}\d{7}$")
COLUMNS = {"교과목 번호": "code", "교과목명": "name", "분반": "section", "학점": "credits",
           "교수명": "professor", "강의실/시간": "time_room", "구분": "type", "제한인원": "capacity"}


def _norm(text):
    return re.sub(r"\s+", "", str(text or "")).lower()


def _clean_number(value):
    text = str(value).strip()
    return text[:-2] if text.endswith(".0") else text


def _read_rows(path):
    """Return the rows of an .xls or .csv file as lists of strings."""
    if path.suffix.lower() == ".csv":
        with open(path, encoding="utf-8-sig", newline="") as f:
            return [list(r) for r in csv.reader(f)]
    import xlrd  # .xls (BIFF) as exported by the PNU student system
    book = xlrd.open_workbook(str(path))
    rows = []
    for sheet in book.sheets():
        rows += [[str(c.value).strip() for c in sheet.row(r)] for r in range(sheet.nrows)]
    return rows


def load_file(path):
    rows = _read_rows(path)
    major_label = next((r[0] for r in rows if r and r[0] and "전공" in r[0]), path.stem)
    major = re.sub(r"\(.*?\)", "", major_label).strip()          # "AI전공(59511B)" -> "AI전공"
    header, offerings = None, []
    for row in rows:
        if "교과목 번호" in row:
            header = {i: COLUMNS[h] for i, h in enumerate(row) if h in COLUMNS}
            continue
        if not header:
            continue
        rec = {field: row[i] if i < len(row) else "" for i, field in header.items()}
        if not CODE_RE.match(rec.get("code", "")):
            continue                                              # skip blank and footer rows
        rec["credits"] = _clean_number(rec.get("credits", ""))
        rec.update({"major": major, "major_label": major_label, "semester": TARGET_SEMESTER,
                    "source_file": path.name})
        offerings.append(rec)
    return offerings


class Catalog:
    def __init__(self, folder=OFFERINGS_DIR):
        self.offerings = []
        folder = Path(folder)
        if folder.exists():
            for path in sorted(folder.iterdir()):
                if path.suffix.lower() in (".xls", ".csv"):
                    self.offerings += load_file(path)
        self.majors = sorted({o["major"] for o in self.offerings})

    def for_major(self, major):
        return [o for o in self.offerings if o["major"] == major]

    def search(self, query, limit=12):
        """Match course code, course name or professor (spaces and case ignored)."""
        q = _norm(query)
        if not q:
            return []
        hits = [o for o in self.offerings
                if q in _norm(o["code"]) or q in _norm(o["name"]) or q in _norm(o["professor"])
                or _norm(o["name"]).startswith(q[:4]) and len(q) >= 4]
        return [{k: o[k] for k in ("major", "code", "name", "section", "credits", "professor", "time_room",
                                   "semester")} for o in hits[:limit]]

    def describe(self):
        return f"{TARGET_SEMESTER} 개설강좌일람표: " + (", ".join(self.majors) if self.majors else "없음")
