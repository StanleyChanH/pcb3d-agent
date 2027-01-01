#!/usr/bin/env python3
"""Via current capacity and count calculator (cross-sectional-area method).

Models the plated via barrel as a round conductor whose effective
cross-section is the barrel wall:

    A = pi * drill * plating_thickness

Current per via is then derived from the classic IPC-2221 external-layer
formula  I = 0.048 * dT^0.44 * A^0.725  (A in mil^2, dT in degC) with
dT defaulting to 10 degC. Reports the required number of parallel vias,
barrel resistance over the board thickness, voltage drop and dissipation.

Contract (docs/CONTRACTS.md section 6):
    python vias.py --current 2.0 --via-diameter 0.6 --drill 0.3
Output: {"ok": true, "inputs": {...}, "results": {...}, "notes": [...]}
Exit 1 with {"ok": false, "error": {...}} on bad input.
Python 3.10+, stdlib only.
"""

import argparse
import json
import math
import sys

K_EXTERNAL = 0.048
MIL_TO_MM = 0.0254
MM2_TO_MIL2 = 1550.0031  # 1 mm^2 = (1000/25.4)^2 mil^2
RHO_COPPER_20C = 1.724e-8
DEFAULT_PLATING_UM = 25.0      # typical finished via-wall plating
DEFAULT_THICKNESS_MM = 1.6     # typical FR4 board thickness
DEFAULT_TEMP_RISE_C = 10.0


def via_current_a(area_mil2: float, temp_rise_c: float) -> float:
    """IPC-2221 external formula applied to the barrel wall area."""
    return K_EXTERNAL * (temp_rise_c ** 0.44) * (area_mil2 ** 0.725)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Thermal via current capacity calculator")
    p.add_argument("--current", type=float, required=True, help="current to carry in A")
    p.add_argument("--via-diameter", type=float, required=True, help="via pad diameter in mm")
    p.add_argument("--drill", type=float, required=True, help="via finished drill diameter in mm")
    p.add_argument("--plating-um", type=float, default=DEFAULT_PLATING_UM,
                   help="finished plating thickness of the barrel wall in um (default 25)")
    p.add_argument("--board-thickness-mm", type=float, default=DEFAULT_THICKNESS_MM,
                   help="board thickness = barrel length in mm (default 1.6)")
    p.add_argument("--temp-rise", type=float, default=DEFAULT_TEMP_RISE_C,
                   help="allowed temperature rise in degC (default 10)")
    args = p.parse_args(argv)

    inputs = {
        "current_a": args.current,
        "via_diameter_mm": args.via_diameter,
        "drill_mm": args.drill,
        "plating_um": args.plating_um,
        "board_thickness_mm": args.board_thickness_mm,
        "temp_rise_c": args.temp_rise,
    }

    if args.current <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_CURRENT", "message": "--current must be > 0"}}))
        return 1
    if args.via_diameter <= 0 or args.drill <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_GEOMETRY", "message": "--via-diameter and --drill must be > 0"}}))
        return 1
    if args.via_diameter <= args.drill:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_GEOMETRY",
            "message": "--via-diameter (pad) must be larger than --drill",
            "hint": "JLC: via pad >= drill + 0.1 mm (drill + 0.15 mm preferred)"}}))
        return 1
    if args.plating_um <= 0 or args.board_thickness_mm <= 0 or args.temp_rise <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_PARAMETER", "message": "plating, thickness and temp-rise must be > 0"}}))
        return 1

    area_mm2 = math.pi * args.drill * (args.plating_um / 1000.0)
    area_mil2 = area_mm2 * MM2_TO_MIL2
    i_per_via = via_current_a(area_mil2, args.temp_rise)
    count = math.ceil(args.current / i_per_via)
    area_m2 = area_mm2 * 1e-6
    resistance_ohm = RHO_COPPER_20C * (args.board_thickness_mm / 1000.0) / area_m2
    annular_ring_mm = (args.via_diameter - args.drill) / 2.0

    out = {
        "ok": True,
        "inputs": inputs,
        "results": {
            "barrel_area_mm2": round(area_mm2, 6),
            "barrel_area_mil2": round(area_mil2, 3),
            "current_per_via_a": round(i_per_via, 4),
            "count": count,
            "resistance_per_via_ohm": round(resistance_ohm, 6),
            "voltage_drop_v": round(args.current * resistance_ohm, 6),
            "power_w": round(args.current * args.current * resistance_ohm, 6),
            "annular_ring_mm": round(annular_ring_mm, 4),
        },
        "notes": [
            "Cross-sectional-area method: barrel wall A = pi*drill*plating (25 um default plating); "
            "capacity from IPC-2221 external formula at 10 degC rise.",
            "count = ceil(current / current_per_via); spread vias close together around the pad "
            "so they share current through the connecting copper, not just electrically in parallel.",
            "Short vias cooled by planes carry far more than long traces of the same section; the "
            "IPC-2221 figure is a conservative thermal estimate, not a fuse rating.",
            "JLC minimums (standard profiles): drill >= 0.15 mm finished, via pad >= drill + 0.1 mm "
            "(drill + 0.15 mm preferred); keep vias out of BGA pads unless tented/plugged per rules.",
            "annular_ring_mm shown is (pad - drill)/2; keep >= 0.15 mm for reliable fabrication.",
        ],
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
