#!/usr/bin/env python3
"""IPC-2221 trace width calculator (simplified IPC-2152 fallback).

Computes minimum trace width for a given current, copper weight and
temperature rise, for external and internal layers, using the classic
IPC-2221 formula  I = k * dT^0.44 * A^0.725  (A in mil^2, I in A, dT in degC;
k = 0.048 external / 0.024 internal).

A conservative fallback width of 2*sqrt(A_mil^2) is also reported; the
recommended width is the larger of the two. Resistance, voltage drop and
power dissipation are computed for the requested length at 20 degC.

Contract (docs/CONTRACTS.md section 6):
    python trace_width.py --current 1.0 --copper-oz 1 --temp-rise 10 [--length 50]
Output: {"ok": true, "inputs": {...}, "results": {...}, "notes": [...]}
Exit 1 with {"ok": false, "error": {...}} on bad input.
Python 3.10+, stdlib only.
"""

import argparse
import json
import math
import sys

# Constants
K_EXTERNAL = 0.048  # IPC-2221 coefficient, external layers
K_INTERNAL = 0.024  # IPC-2221 coefficient, internal layers
MIL_TO_MM = 0.0254
UM_PER_OZ = 35.0  # JLC/EasyEDA convention: 1 oz copper = 35 um
MIL2_TO_M2 = 6.4516e-10
RHO_COPPER_20C = 1.724e-8  # ohm*m at 20 degC
DEFAULT_LENGTH_MM = 50.0


def cross_section_area_mil2(current_a: float, temp_rise_c: float, k: float) -> float:
    """Invert IPC-2221: A_mil2 = (I / (k * dT^0.44)) ** (1 / 0.725)."""
    a_mil2 = (current_a / (k * (temp_rise_c ** 0.44))) ** (1.0 / 0.725)
    return a_mil2


def width_for_layer(current_a: float, temp_rise_c: float, k: float,
                    copper_oz: float) -> dict:
    a_mil2 = cross_section_area_mil2(current_a, temp_rise_c, k)
    # copper thickness in mil: 35 um per oz -> mil = um / 25.4
    thickness_mil = (UM_PER_OZ * copper_oz) / 25.4
    width_ipc_mil = a_mil2 / thickness_mil
    width_conservative_mil = 2.0 * math.sqrt(a_mil2)
    width_mil = max(width_ipc_mil, width_conservative_mil)
    return {
        "area_mil2": round(a_mil2, 4),
        "thickness_mil": round(thickness_mil, 4),
        "width_ipc2221_mil": round(width_ipc_mil, 3),
        "width_ipc2221_mm": round(width_ipc_mil * MIL_TO_MM, 4),
        "width_conservative_mil": round(width_conservative_mil, 3),
        "width_conservative_mm": round(width_conservative_mil * MIL_TO_MM, 4),
        "width_mm": round(width_mil * MIL_TO_MM, 4),
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="IPC-2221 trace width calculator")
    p.add_argument("--current", type=float, required=True, help="continuous current in A")
    p.add_argument("--copper-oz", type=float, required=True, help="copper weight in oz (1, 2, ...)")
    p.add_argument("--temp-rise", type=float, required=True, help="allowed temperature rise in degC")
    p.add_argument("--length", type=float, default=DEFAULT_LENGTH_MM,
                   help="trace length in mm for resistance/drop (default 50)")
    args = p.parse_args(argv)

    inputs = {
        "current_a": args.current,
        "copper_oz": args.copper_oz,
        "temp_rise_c": args.temp_rise,
        "length_mm": args.length,
    }

    if args.current <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_CURRENT", "message": "--current must be > 0",
            "hint": "pass the continuous (thermal RMS) current in amperes"}}))
        return 1
    if args.copper_oz <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_COPPER", "message": "--copper-oz must be > 0",
            "hint": "1 oz is the JLC default outer weight"}}))
        return 1
    if args.temp_rise <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_TEMP_RISE", "message": "--temp-rise must be > 0",
            "hint": "10 degC is a common conservative budget"}}))
        return 1
    if args.length <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_LENGTH", "message": "--length must be > 0"}}))
        return 1

    ext = width_for_layer(args.current, args.temp_rise, K_EXTERNAL, args.copper_oz)
    internal = width_for_layer(args.current, args.temp_rise, K_INTERNAL, args.copper_oz)

    # Resistance / drop / power on the external-layer recommendation at 20 degC
    area_m2 = ext["area_mil2"] * MIL2_TO_M2
    length_m = args.length / 1000.0
    resistance_ohm = RHO_COPPER_20C * length_m / area_m2
    voltage_drop_v = args.current * resistance_ohm
    power_w = args.current * args.current * resistance_ohm

    out = {
        "ok": True,
        "inputs": inputs,
        "results": {
            "external": ext,
            "internal": internal,
            "resistance_ohm": round(resistance_ohm, 6),
            "voltage_drop_v": round(voltage_drop_v, 6),
            "power_w": round(power_w, 6),
        },
        "notes": [
            "IPC-2221: I = k*dT^0.44*A^0.725, k=0.048 external / 0.024 internal; simplified "
            "conservative fallback width = 2*sqrt(area); recommended width_mm is the larger of the two.",
            "1 oz copper assumed 35 um (JLC/EasyEDA convention). IPC-2152 (real charts) allows "
            "narrower traces than IPC-2221 in most cases; IPC-2221 here is deliberately conservative.",
            "Resistance/voltage_drop/power computed for the EXTERNAL layer width at 20 degC "
            "(rho = 1.724e-8 ohm*m); resistance rises ~0.4%/degC above 20 degC.",
            "Round the width UP to the EDA grid and never go below the JLC minimum "
            "(0.10 mm for 1-2 layer 1 oz, 0.09 mm multilayer - see .pcb3d/kit/rules/jlc-capabilities.yaml).",
            "For pulsed loads use the thermal RMS current, not the peak; for >3 A consider "
            "2 oz copper, a copper pour, or stitching vias (see vias.py).",
        ],
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
