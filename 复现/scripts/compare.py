#!/usr/bin/env python3
"""Run both builds on each fixture. Verify primary diagnostics and complete XML paths."""
from pathlib import Path
import csv, subprocess, sys, xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
flags = ["--std=c++17", "--enable=warning", "--quiet"]
# expected ID, severity, (line, column) in source order, new declaration or None
tests = {
    "01_direct.cpp": ("uninitvar", "error", [(3, 12)], None),
    "02_initialized.cpp": None,
    "03_partial.cpp": ("uninitvar", "warning", [(3, 9), (6, 12)], (2, 9)),
    "04_complete.cpp": None,
    "extra/reverse.cpp": ("uninitvar", "warning", [(3, 9), (6, 12)], (2, 9)),
    "extra/same_name.cpp": ("uninitvar", "warning", [(5, 13), (7, 16)], (4, 13)),
    "extra/early_return.cpp": None,
    "extra/nested.cpp": ("legacyUninitvar", "error", [(9, 12)], None),
}
def require(ok, message):
    if not ok:
        raise SystemExit("FAILED: " + message)

def execute(cmd):
    p = subprocess.run(cmd, cwd=root, capture_output=True, check=True)
    require(not p.stdout, f"unexpected stdout from {cmd}: {p.stdout!r}")
    return p.stderr

def inspect(exe, path, out):
    out.mkdir(parents=True, exist_ok=True)
    file = "cases/" + path
    # Separate invocations keep source text and structured output independently inspectable.
    plain = execute([exe, *flags, file])
    xml = execute([exe, *flags, "--xml", "--xml-version=2", file])
    stem = Path(file).stem
    (out / (stem + ".txt")).write_bytes(plain)
    (out / (stem + ".xml")).write_bytes(xml)
    doc = ET.fromstring(xml)
    require(doc.find("cppcheck").get("version") == "2.18.0", file+" version")
    diagnostics = doc.findall("errors/error")
    require(len(diagnostics) == int(tests[path] is not None), file+" count")
    if not diagnostics:
        require(not plain, file+" expected no text diagnostics")
        return None, [], plain
    error = diagnostics[0]
    loc = list(reversed([x.attrib for x in error.findall("location")]))
    require(all(x["file"] == file for x in loc), file+" wrong file")
    require(error.findtext("symbol") == "x", file+" variable")
    require(error.get("msg") == "Uninitialized variable: x", file+" message")
    return error.attrib, loc, plain

def pos(loc):
    return [(int(x["line"]), int(x["column"])) for x in loc]

def fmt(loc):
    return " -> ".join(x["line"] for x in loc) or "-"

def main():
    if len(sys.argv) != 4:
        sys.exit("Usage: compare.py BASE_EXE PATCHED_EXE OUTPUT_DIR")
    base, patch, out = [Path(x).resolve() for x in sys.argv[1:]]
    require(base != patch, "supply two different binaries")
    rows = []
    for path, expected in tests.items():
        d0, l0, txt0 = inspect(base, path, out / "base")
        d1, l1, txt1 = inspect(patch, path, out / "patched")
        require(d0 == d1, path+" diagnostic attributes changed")
        if expected:
            ident, sev, points, decl = expected
            require((d0["id"], d0["severity"]) == (ident, sev), path+" class")
            require(pos(l0) == points, path+" original locations")
            if decl:
                require(l1[1:] == l0 and pos(l1[:1]) == [decl], path+" added location")
                require(l1[0].get("info") == "Local variable 'x' declared without initialization here.", path+" declaration text")
                require(txt1.count(b"declared without initialization here.") == 1, path+" missing/duplicate note")
            else:
                require(l0 == l1 and txt0 == txt1, path+" unexpected change")
        rows.append([path, d0["id"] if d0 else "-", d0["severity"] if d0 else "-", fmt(l0), fmt(l1)])
    with (out / "results.csv").open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["case","id","severity","base_lines","patched_lines"], *rows])
    print(f'{"Case":<25}{"ID":<18}{"Level":<10}{"Base":<10}Patched')
    for name, ident, sev, before, after in rows:
        print(f'{name:<25}{ident:<18}{sev:<10}{before:<10}{after}')
    print("PASS  8/8 cases | 5 diagnostics per build | 3 extra declaration notes")
if __name__ == "__main__":
    main()
