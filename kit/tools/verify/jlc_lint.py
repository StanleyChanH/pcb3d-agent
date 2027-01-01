#!/usr/bin/env python3
"""JLC capability lint over pcb3d evidence — the checks the EDA's own DRC does not do:
components outside the board outline, holes too close to the edge, copper too close to the edge,
board size / thickness / copper count vs a capability profile, and the native DRC gate itself.

Inputs are JSON evidence produced by the kit: enclosure/board.json (geometry, mm), .pcb3d/evidence/pcb-drc.json
(native DRC), .pcb3d/evidence/gerber.json (fab gate). All geometry is read-only analysis.

Usage: jlc_lint.py --board-json enclosure/board.json [--drc .pcb3d/evidence/pcb-drc.json]
                   [--gerber-report .pcb3d/evidence/gerber.json] [--rules rules/jlc-capabilities.yaml]
                   [--profile standard_2layer] [--out …]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, err, load_rules, profile_limits  # noqa: E402


def _point_in_poly(pt, poly) -> bool:
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xin:
                inside = not inside
    return inside


def _dist_to_edge(pt, poly) -> float:
    best = float("inf")
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / L2))
        ex, ey = ax + t * dx - pt[0], ay + t * dy - pt[1]
        best = min(best, (ex * ex + ey * ey) ** 0.5)
    return best


def _corners(c: dict) -> list[tuple[float, float]]:
    mn, mx = c["bbox"]["min"], c["bbox"]["max"]
    return [(mn[0], mn[1]), (mx[0], mn[1]), (mn[0], mx[1]), (mx[0], mx[1])]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board-json", required=True)
    ap.add_argument("--drc", default=None)
    ap.add_argument("--gerber-report", default=None)
    ap.add_argument("--rules", default=None)
    ap.add_argument("--profile", default="standard_2layer")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    bp = Path(a.board_json)
    if not bp.exists():
        emit(err("NO_BOARD", f"board.json not found: {bp}"), a.out)
        return 1
    b = json.loads(bp.read_text(encoding="utf-8"))
    rules = load_rules(a.rules)
    lim = profile_limits(rules, a.profile)
    try:
        hole_edge_min = float((rules.get("board") or {}).get("hole_to_edge_mm") or 0.3)
    except (TypeError, ValueError):
        hole_edge_min = 0.3
    v: list[dict] = []

    def add(rule, severity, msg, data=None):
        v.append({"rule": rule, "severity": severity, "msg": msg, **({"data": data} if data is not None else {})})

    poly = [tuple(p) for p in b["outline"]["points"]]
    if len(poly) > 1 and poly[0] == poly[-1]:
        poly = poly[:-1]
    overhang_ok = ("connector", "mechanical")
    for c in b.get("components", []):
        corners = _corners(c)
        if not all(_point_in_poly(k, poly) for k in corners):
            sev = "warning" if c.get("kind") in overhang_ok else "error"
            add("JLC-OUTLINE", sev, f"{c['designator']} ({c.get('kind')}) extends outside the board outline" + (" — allowed for edge connectors, confirm the overhang is intended" if sev == "warning" else ""), {"designator": c["designator"], "kind": c.get("kind")})
        else:
            edge = min(_dist_to_edge(k, poly) for k in corners)
            if edge < lim["copper_to_edge_mm"]:
                add("JLC-COPPER-EDGE", "warning" if c.get("kind") in overhang_ok else "error", f"{c['designator']} body is {edge:.2f} mm from the board edge (< {lim['copper_to_edge_mm']} mm copper-to-edge)", {"designator": c["designator"], "distance_mm": round(edge, 3)})
    for h in b.get("mounting_holes", []):
        d = _dist_to_edge((h["x"], h["y"]), poly) - float(h["d"]) / 2
        if d < hole_edge_min:
            add("JLC-HOLE-EDGE", "error", f"mounting hole {h.get('designator')} edge is {d:.2f} mm from the board edge (< {hole_edge_min} mm)", {"designator": h.get("designator"), "clearance_mm": round(d, 3)})
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    th = float(b.get("thickness", 1.6))
    layers = int(b.get("copperLayers", 2))
    if lim["known"]:
        if w < lim["min_w_mm"] or h < lim["min_h_mm"]:
            add("JLC-SIZE", "error", f"board {w:.1f}×{h:.1f} mm below minimum {lim['min_w_mm']}×{lim['min_h_mm']}")
        if w > lim["max_w_mm"] or h > lim["max_h_mm"]:
            add("JLC-SIZE", "error", f"board {w:.1f}×{h:.1f} mm above maximum {lim['max_w_mm']}×{lim['max_h_mm']} for profile {a.profile}")
        if lim["thickness_mm_options"] and not any(abs(th - t) < 0.05 for t in lim["thickness_mm_options"]):
            add("JLC-THICKNESS", "error", f"thickness {th} mm is not a standard option {lim['thickness_mm_options']} for {a.profile}")
        if lim["max_copper_layers"] and layers > lim["max_copper_layers"]:
            add("JLC-LAYERS", "error", f"{layers} copper layers exceed profile {a.profile} ({lim['max_copper_layers']})")
    # native DRC evidence (if present)
    if a.drc and Path(a.drc).exists():
        drc = json.loads(Path(a.drc).read_text(encoding="utf-8"))
        gate = drc.get("gate") or {}
        passed = gate.get("passed") if "passed" in gate else (drc.get("strictPassed") is True and not ((drc.get("placement") or {}).get("componentsOutsideOutline")))
        for o in ((drc.get("placement") or {}).get("componentsOutsideOutline")) or []:
            add("JLC-OUTLINE", "error", f"{o.get('designator')} placed outside the board outline (native DRC does not flag this)", o)
        if not passed:
            add("DRC-NOT-CLEAN", "error", f"native PCB DRC gate not passed (state {drc.get('state')}, {drc.get('violationCount')} violations)")
    if a.gerber_report and Path(a.gerber_report).exists():
        g = json.loads(Path(a.gerber_report).read_text(encoding="utf-8"))
        for p in g.get("problems", []):
            if p.get("severity") == "error":
                add("GERBER", "error", p["msg"])
    result = {
        "ok": not any(x["severity"] == "error" for x in v),
        "profile": a.profile,
        "board": {"w_mm": round(w, 3), "h_mm": round(h, 3), "thickness_mm": th, "copper_layers": layers},
        "violations": v,
        "problems": [x for x in v if x["severity"] == "error"],
        "semantics": "ok === no violation with severity 'error'. Warnings must be reviewed explicitly (JLC-OUTLINE for connectors, JLC-COPPER-EDGE).",
    }
    emit(result, a.out)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
