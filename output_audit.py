"""Snapshot inputs and inspect newly written deliverables without executing them."""
import argparse
import ast
import csv
import json
import os
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_FILE = 32 * 2**20
MAX_FILES = 10000

def snapshot(roots):
    files = {}
    for root in roots:
        p = Path(root)
        if not p.exists():
            continue
        if p.is_file():
            paths = [p]
        else:
            paths = (Path(d)/n for d, dirs, names in os.walk(p, followlinks=False)
                     for n in _filter_dirs(d, dirs, names))
        for f in paths:
            if f.is_symlink():
                continue
            try:
                st = f.stat()
                if f.is_file():
                    files[str(f.absolute())] = [st.st_size, st.st_mtime_ns]
            except OSError:
                continue
            if len(files) >= MAX_FILES:
                return files, True
    return files, False

def _filter_dirs(directory, dirs, names):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".venv", "node_modules")
               and not Path(directory, d).is_symlink()]
    return names

def inspect_archive(path):
    issues = []
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > 10000 or sum(i.file_size for i in infos) > 128 * 2**20:
            return ["Archive exceeds inspection limit"]
        names = {i.filename for i in infos}
        if any(n.startswith("/") or ".." in Path(n).parts for n in names):
            issues.append("Unsafe archive path")
        for i in infos:
            if i.file_size > MAX_FILE:
                continue
            if i.filename.endswith((".xml", ".rels")):
                try:
                    root = ET.fromstring(z.read(i))
                    if i.filename.startswith("xl/worksheets/"):
                        ns = {"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                        cells = root.findall(".//s:c", ns)
                        errors = [c.get("r") for c in cells if c.get("t") == "e"]
                        uncached = [c.get("r") for c in cells if c.find("s:f", ns) is not None
                                    and c.find("s:v", ns) is None]
                        if errors:
                            issues.append(f"{i.filename}: spreadsheet errors {errors[:12]}")
                        if uncached:
                            issues.append(f"{i.filename}: formulas without cached values {uncached[:12]}")
                except ET.ParseError:
                    issues.append(f"Malformed XML: {i.filename}")
        if path.suffix.lower() == ".docx" and "word/document.xml" not in names:
            issues.append("Missing Word document body")
        if path.suffix.lower() in (".xlsx", ".xlsm") and "xl/workbook.xml" not in names:
            issues.append("Missing workbook")
    return issues

def inspect_file(path):
    if path.stat().st_size > MAX_FILE:
        return ["File exceeds inspection limit"]
    ext = path.suffix.lower()
    try:
        if ext in (".zip", ".xlsx", ".xlsm", ".docx", ".pptx"):
            return inspect_archive(path)
        if ext == ".py":
            ast.parse(path.read_text(encoding="utf-8"))
        elif ext == ".json":
            json.loads(path.read_text(encoding="utf-8"))
        elif ext == ".csv":
            with path.open(newline="", encoding="utf-8-sig") as f:
                widths = {len(row) for row in csv.reader(f) if row}
            if len(widths) > 1:
                return ["Inconsistent CSV row widths"]
        elif ext == ".ifc":
            s = path.read_text(encoding="utf-8", errors="replace")
            if "ISO-10303-21" not in s or "END-ISO-10303-21" not in s:
                return ["Missing STEP envelope markers"]
    except (ValueError, OSError, SyntaxError, zipfile.BadZipFile, UnicodeError) as e:
        return [str(e)[:250]]
    return []

def audit(baseline, roots):
    old = json.loads(Path(baseline).read_text())
    current, capped = snapshot(roots)
    changed = [p for p,s in current.items() if old["files"].get(p) != s]
    issues = {}
    for p in changed:
        found = inspect_file(Path(p))
        if found:
            issues[p] = found
    return {"changed_count": len(changed), "changed": changed[:150], "issues": dict(list(issues.items())[:60]),
            "scan_limited": capped or old.get("limited", False),
            "removed": [p for p in old["files"] if p not in current][:50]}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["snapshot", "audit"])
    p.add_argument("baseline")
    p.add_argument("roots", nargs="+")
    a = p.parse_args()
    if a.mode == "snapshot":
        files, limited = snapshot(a.roots)
        Path(a.baseline).write_text(json.dumps({"files":files, "limited":limited}))
        print(json.dumps({"files":len(files), "limited":limited}))
    else:
        print(json.dumps(audit(a.baseline, a.roots)))

if __name__ == "__main__":
    main()
