#!/usr/bin/env python3
"""Fabrication package gate: the files JLCPCB needs exist, are non-empty and are named unambiguously.

Usage: fab_package_check.py --fab hardware/fab [--out …]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, err  # noqa: E402

REQUIRED = [
    ("gerber", ["*_Gerber.zip", "*Gerber*.zip", "*.zip"]),
    ("bom", ["*_BOM.xlsx", "*BOM*.xlsx", "*BOM*.csv", "*BOM*.tsv"]),
    ("cpl", ["*_CPL.xlsx", "*CPL*.xlsx", "*CPL*.csv", "*CPL*.tsv", "*PickAndPlace*.xlsx"]),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fab", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    d = Path(a.fab)
    if not d.is_dir():
        emit(err("NO_FAB_DIR", f"not a directory: {d}"), a.out)
        return 1
    missing, empty, found, naming = [], [], {}, []
    for kind, patterns in REQUIRED:
        hit = None
        for pat in patterns:
            cands = sorted(p for p in d.glob(pat) if p.is_file())
            if cands:
                hit = cands
                break
        if not hit:
            missing.append(kind)
            continue
        if len(hit) > 1:
            naming.append({"kind": kind, "files": [p.name for p in hit], "msg": "multiple candidates; rename to <board>_Gerber.zip / <board>_BOM.xlsx / <board>_CPL.xlsx"})
        for p in hit:
            if p.stat().st_size == 0:
                empty.append(str(p))
        found[kind] = [str(p) for p in hit]
    problems = []
    if missing:
        problems.append({"severity": "error", "rule": "FAB-MISSING", "msg": f"missing fabrication files: {missing}"})
    if empty:
        problems.append({"severity": "error", "rule": "FAB-EMPTY", "msg": f"empty files: {empty}"})
    if naming:
        problems.append({"severity": "warning", "rule": "FAB-NAMING", "msg": "ambiguous file names", "data": naming})
    has_notes = (d / "FABRICATION.md").exists()
    if not has_notes:
        problems.append({"severity": "info", "rule": "FAB-NOTES", "msg": "no FABRICATION.md (board parameters for the order page)"})
    result = {"ok": not any(x["severity"] == "error" for x in problems), "dir": str(d), "missing": missing, "empty": empty, "naming": naming, "found": found, "fabrication_notes": has_notes, "problems": problems}
    emit(result, a.out)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
