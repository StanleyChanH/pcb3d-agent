#!/usr/bin/env python3
"""CPL (pick-and-place) gate: every SMT designator in the BOM has a CPL row with X/Y/layer.

Usage: cpl_check.py --cpl hardware/fab/board_CPL.xlsx --bom hardware/fab/board_BOM.xlsx [--out …]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, err, read_table  # noqa: E402


def _split_des(s: str) -> list[str]:
    return [d.strip() for d in re.split(r"[,\s;]+", s or "") if d.strip()]


def _pick(row, *names):
    for n in names:
        for k in row:
            if k and k.strip().lower() == n.lower() and str(row[k]).strip():
                return str(row[k]).strip()
    return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cpl", required=True)
    ap.add_argument("--bom", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    for f in (a.cpl, a.bom):
        if not Path(f).exists():
            emit(err("NO_FILE", f"not found: {f}"), a.out)
            return 1
    cpl = read_table(a.cpl)
    bom = read_table(a.bom)
    cpl_rows = {}
    for r in cpl:
        des = _pick(r, "Designator", "Designators", "RefDes", "Component")
        for d in _split_des(des):
            cpl_rows[d] = {"x": _pick(r, "Mid X", "X", "PosX"), "y": _pick(r, "Mid Y", "Y", "PosY"), "layer": _pick(r, "Layer", "Side")}
    bom_des = []
    for r in bom:
        if _pick(r, "Add into BOM", "Add Into BOM").lower() in ("no", "false", "0"):
            continue
        bom_des += _split_des(_pick(r, "Designator", "Designators"))
    missing = [d for d in bom_des if d not in cpl_rows]
    bad_xy = [d for d, v in cpl_rows.items() if not v["x"] or not v["y"]]
    bottom = [d for d, v in cpl_rows.items() if v["layer"].strip().lower() in ("b", "bot", "bottom", "bottom layer")]
    problems = []
    if missing:
        problems.append({"severity": "error", "rule": "CPL-MISSING", "msg": f"BOM designators without CPL row: {missing}"})
    if bad_xy:
        problems.append({"severity": "error", "rule": "CPL-XY", "msg": f"CPL rows without X/Y: {bad_xy}"})
    result = {
        "ok": not any(x["severity"] == "error" for x in problems),
        "cpl": a.cpl,
        "bom": a.bom,
        "rows": len(cpl),
        "designators": len(cpl_rows),
        "missing_designators": missing,
        "bottom_side": bottom,
        "origin_note": "CPL coordinates use the EDA origin unless a fiducial-based offset is applied at the assembler; confirm in the JLCPCB order page preview.",
        "problems": problems,
    }
    emit(result, a.out)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
