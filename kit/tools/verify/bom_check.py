#!/usr/bin/env python3
"""BOM gate: every row needs a real LCSC C-number; classify Basic/Extended; flag pseudo numbers.

The EDA's BOM export carries `Supplier Part` but usually no `JLCPCB Part Class` column, so the class is
resolved per designator from (1) the BOM itself, (2) a Protel2 netlist (--netlist), (3) a JSON map
(--part-classes {"C123": "basic"}), in that order. A row whose class stays unknown is an error when the
rules say `part_class.unknown.policy: fail-bom-check`.

Usage: bom_check.py --bom hardware/fab/board_BOM.xlsx [--netlist hardware/exports/netlist.net]
                   [--part-classes .pcb3d/evidence/part-classes.json] [--rules rules/jlc-capabilities.yaml] [--out …]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import class_map_from_netlist, emit, err, load_rules, normalize_class, read_table  # noqa: E402

LCSC_RE = re.compile(r"^C\d{3,}$")


def _split_des(s: str) -> list[str]:
    return [d.strip() for d in re.split(r"[,\s;]+", s or "") if d.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bom", required=True)
    ap.add_argument("--netlist", default=None)
    ap.add_argument("--part-classes", default=None)
    ap.add_argument("--rules", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    p = Path(a.bom)
    if not p.exists():
        emit(err("NO_BOM", f"BOM not found: {p}"), a.out)
        return 1
    rules = load_rules(a.rules)
    pseudo_cfg = rules.get("pseudo_lcsc") or {}
    pseudo_prefixes = tuple(pseudo_cfg.get("prefixes") or ([pseudo_cfg["prefix"]] if pseudo_cfg.get("prefix") else ["C99"]))
    unknown_policy = ((rules.get("part_class") or {}).get("unknown") or {}).get("policy", "fail-bom-check")
    try:
        rows = read_table(p)
    except Exception as e:  # noqa: BLE001
        emit(err("BAD_BOM", f"cannot read BOM: {e}"), a.out)
        return 1

    def pick(row, *names):
        for n in names:
            for k in row:
                if k and k.strip().lower() == n.lower() and str(row[k]).strip():
                    return str(row[k]).strip()
        return ""

    by_des: dict[str, str] = dict(class_map_from_netlist(a.netlist)) if a.netlist else {}
    by_lcsc: dict[str, str] = {}
    if a.part_classes and Path(a.part_classes).exists():
        raw = json.loads(Path(a.part_classes).read_text(encoding="utf-8"))
        items = raw.get("parts", raw) if isinstance(raw, dict) else {}
        for k, v in (items or {}).items():
            cls = normalize_class(v if isinstance(v, str) else (v or {}).get("partClass", ""))
            if cls:
                by_lcsc[str(k).upper()] = cls

    missing, pseudo, rows_out, problems = [], [], [], []
    basic = extended = unknown = 0
    has_class_column = False
    for i, r in enumerate(rows, start=1):
        lcsc = pick(r, "Supplier Part", "LCSC Part Number", "LCSC", "Supplier Part Number")
        cls_raw = pick(r, "JLCPCB Part Class", "Part Class")
        des = pick(r, "Designator", "Designators")
        qty = pick(r, "Quantity", "Qty")
        mpn = pick(r, "Manufacturer Part", "MPN")
        if cls_raw:
            has_class_column = True
        des_list = _split_des(des)
        classes: set[str] = set()
        if normalize_class(cls_raw):
            classes = {normalize_class(cls_raw)}
        else:
            for d in des_list:
                c = by_des.get(d) or by_lcsc.get(lcsc.upper(), "")
                if c:
                    classes.add(c)
        if not classes and lcsc:
            c = by_lcsc.get(lcsc.upper(), "")
            if c:
                classes.add(c)
        if not lcsc:
            missing.append({"row": i, "designators": des, "mpn": mpn})
        elif lcsc.startswith(pseudo_prefixes) or not LCSC_RE.match(lcsc):
            pseudo.append({"row": i, "designators": des, "lcsc": lcsc})
        cls = ""
        if len(classes) == 1:
            cls = classes.pop()
        elif len(classes) > 1:
            problems.append({"severity": "error", "rule": "BOM-CLASS-MIXED", "msg": f"row {i}: designators {des_list} mix Basic and Extended parts in one line", "data": {"designators": des_list}})
            cls = "mixed"
            extended += 1
        if cls == "basic":
            basic += 1
        elif cls == "extended":
            extended += 1
        elif not cls:
            unknown += 1
        rows_out.append({"row": i, "designators": des_list, "qty": qty, "lcsc": lcsc or None, "part_class": cls or None, "mpn": mpn})

    if missing:
        problems.append({"severity": "error", "rule": "BOM-NO-LCSC", "msg": f"{len(missing)} row(s) without an LCSC part number", "data": missing})
    if pseudo:
        problems.append({"severity": "error", "rule": "BOM-PSEUDO-LCSC", "msg": f"{len(pseudo)} row(s) with a pseudo/invalid LCSC number (prefix {list(pseudo_prefixes)})", "data": pseudo})
    if unknown:
        sev = "error" if unknown_policy == "fail-bom-check" else "warning"
        problems.append({"severity": sev, "rule": "BOM-CLASS-UNKNOWN", "msg": f"{unknown} row(s) without a Basic/Extended classification" + ("" if (has_class_column or a.netlist or a.part_classes) else " — pass --netlist or --part-classes (the EDA BOM export has no class column)")})
    if extended:
        problems.append({"severity": "warning", "rule": "BOM-EXTENDED", "msg": f"{extended} Extended part row(s) incur a JLCPCB loading fee; list them in the review report", "data": [r["designators"] for r in rows_out if r["part_class"] in ("extended", "mixed")]})
    result = {
        "ok": not any(x["severity"] == "error" for x in problems),
        "file": str(p),
        "rows": len(rows),
        "missing_lcsc": missing,
        "pseudo_lcsc": pseudo,
        "basic": basic,
        "extended": extended,
        "unknown_class": unknown,
        "class_source": "bom" if has_class_column else ("netlist" if a.netlist else ("part-classes" if a.part_classes else None)),
        "problems": problems,
        "notes": [
            "Extended parts incur an SMT setup fee at JLCPCB; prefer Basic parts when the design allows it.",
            "Stock is not checked here — verify at order time (JLCPCB parts search or `part lookup`).",
        ],
        "items": rows_out,
    }
    emit(result, a.out)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
