"""Small task-container utilities. No external Python dependencies."""
import argparse
import collections
import csv
import json
import re
import subprocess
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

# Multipliers relative to the base unit for each dimension.
UNITS = {
    "m": ("length", 1), "mm": ("length", .001), "cm": ("length", .01),
    "ft": ("length", .3048), "in": ("length", .0254),
    "m2": ("area", 1), "ft2": ("area", .09290304),
    "m3": ("volume", 1), "ft3": ("volume", .028316846592),
    "N": ("force", 1), "kN": ("force", 1000), "lbf": ("force", 4.4482216152605),
    "Pa": ("pressure", 1), "kPa": ("pressure", 1000), "MPa": ("pressure", 1e6),
    "psi": ("pressure", 6894.757293168), "ksi": ("pressure", 6894757.293168),
    "W": ("power", 1), "kW": ("power", 1000), "MW": ("power", 1e6),
    "L/s": ("flow", .001), "m3/s": ("flow", 1), "gpm_us": ("flow", .0000630901964),
    "V": ("voltage", 1), "kV": ("voltage", 1000),
}

def convert(value, source, target):
    a, x = UNITS[source]
    b, y = UNITS[target]
    if a != b:
        raise ValueError(f"Incompatible dimensions: {a} and {b}")
    return float(value) * x / y

def overlaps(boxes, tolerance=0):
    """Find positive-volume overlaps of axis-aligned boxes in common units.

    Each box has id, min and max arrays of equal dimension. This is a broad
    phase check; rotated solids require a separate geometric intersection test.
    """
    if tolerance < 0:
        raise ValueError("tolerance must be nonnegative")
    result = []
    for i, a in enumerate(boxes):
        if len(a["min"]) != len(a["max"]) or not a["min"] or any(x > y for x,y in zip(a["min"],a["max"])):
            raise ValueError("Invalid box")
        for b in boxes[:i]:
            if len(a["min"]) != len(b["min"]):
                raise ValueError("Dimension mismatch")
            depth = [min(x,y)-max(u,v) for x,y,u,v in
                     zip(a["max"],b["max"],a["min"],b["min"])]
            if all(d > tolerance for d in depth):
                result.append({"a": a["id"], "b": b["id"], "overlap": depth})
    return result

def spreadsheet(path, limit):
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as z:
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            strings = ["".join(e.itertext()) for e in root.findall("s:si", ns)]
        result = {}
        for name in sorted(n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
            cells = []
            root = ET.fromstring(z.read(name))
            for c in root.findall(".//s:c", ns):
                v = c.findtext("s:v", default="", namespaces=ns)
                f = c.findtext("s:f", default="", namespaces=ns)
                if c.get("t") == "s" and v:
                    v = strings[int(v)]
                elif c.get("t") == "inlineStr":
                    v = "".join(c.find("s:is", ns).itertext()) if c.find("s:is", ns) is not None else ""
                if v or f:
                    cells.append({"cell": c.get("r"), "value": v, "formula": f})
                if len(cells) >= limit:
                    break
            result[name] = cells
        return result

def inspect(path, limit):
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".pdf":
        return subprocess.run(["pdftotext", "-layout", str(p), "-"], check=True,
                              capture_output=True, text=True, timeout=90).stdout[:limit*100]
    if ext in (".xlsx", ".xlsm"):
        return spreadsheet(p, limit)
    if ext in (".ifc", ".dxf"):
        text = p.read_text(errors="replace")
        if ext == ".ifc":
            return dict(collections.Counter(re.findall(r"=\s*(IFC[A-Z0-9_]+)\s*\(", text, re.I)))
        lines = text.splitlines()
        return {"entity_types": dict(collections.Counter(
            lines[i+1] for i in range(len(lines)-1) if lines[i].strip() == "0"))}
    if ext == ".csv":
        with p.open(newline="", encoding="utf-8-sig", errors="replace") as f:
            return [r for _, r in zip(range(limit), csv.reader(f))]
    return p.read_text(errors="replace")[:limit*100]

def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="action", required=True)
    i = sub.add_parser("inspect"); i.add_argument("path"); i.add_argument("--limit", type=int, default=100)
    c = sub.add_parser("convert"); c.add_argument("value", type=float); c.add_argument("source"); c.add_argument("target")
    b = sub.add_parser("clash"); b.add_argument("path"); b.add_argument("--tolerance", type=float, default=0)
    a = p.parse_args()
    if a.action == "inspect":
        result = inspect(a.path, max(1, a.limit))
    elif a.action == "convert":
        result = convert(a.value, a.source, a.target)
    else:
        result = overlaps(json.loads(Path(a.path).read_text()), a.tolerance)
    print(result if isinstance(result, str) else json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
