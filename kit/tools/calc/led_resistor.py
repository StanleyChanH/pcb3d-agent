#!/usr/bin/env python3
"""LED series resistor calculator with E96 rounding.

Ideal resistor R = (Vsupply - Vf) / I; then snaps to the nearest E96 (1%)
value and recomputes the actual LED current and resistor dissipation with
the snapped value.

Contract (docs/CONTRACTS.md section 6):
    python led_resistor.py --vsupply 5 --vf 2.0 --current 0.02
Output: {"ok": true, "inputs": {...}, "results": {...}, "notes": [...]}
Exit 1 with {"ok": false, "error": {...}} on bad input.
Python 3.10+, stdlib only.
"""

import argparse
import json
import math
import sys

# E96 (1%) series, mantissas 100..976 (96 values per decade)
E96 = (
    100, 102, 105, 107, 110, 113, 115, 118, 121, 124,
    127, 130, 133, 137, 140, 143, 147, 150, 154, 158,
    162, 165, 169, 174, 178, 182, 187, 191, 196, 200,
    205, 210, 215, 221, 226, 232, 237, 243, 249, 255,
    261, 267, 274, 280, 287, 294, 301, 309, 316, 324,
    332, 340, 348, 357, 365, 374, 383, 392, 402, 412,
    422, 432, 442, 453, 464, 475, 487, 499, 511, 523,
    536, 549, 562, 576, 590, 604, 619, 634, 649, 665,
    681, 698, 715, 732, 750, 768, 787, 806, 825, 845,
    866, 887, 909, 931, 953, 976,
)


def nearest_e96(value: float) -> float:
    """Nearest E96 value to `value` (relative-error metric, lower wins ties)."""
    if value <= 0:
        raise ValueError("value must be > 0")
    k0 = math.floor(math.log10(value)) - 2  # decade of the 100..976 mantissa
    best = None
    best_err = None
    for k in range(k0 - 1, k0 + 2):
        for m in E96:
            candidate = m * (10.0 ** k)
            err = abs(candidate - value) / value
            if best_err is None or err < best_err - 1e-12:
                best_err = err
                best = candidate
    return best


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="LED series resistor calculator (E96)")
    p.add_argument("--vsupply", type=float, required=True, help="supply voltage in V")
    p.add_argument("--vf", type=float, required=True, help="LED forward voltage in V")
    p.add_argument("--current", type=float, required=True, help="target LED current in A")
    args = p.parse_args(argv)

    inputs = {
        "vsupply_v": args.vsupply,
        "vf_v": args.vf,
        "current_a": args.current,
    }

    if args.current <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_CURRENT", "message": "--current must be > 0"}}))
        return 1
    if args.vsupply <= args.vf:
        print(json.dumps({"ok": False, "error": {
            "code": "NO_HEADROOM",
            "message": "--vsupply must exceed --vf",
            "hint": "an LED needs series headroom; raise the rail or pick a lower-Vf LED"}}))
        return 1

    r_ideal = (args.vsupply - args.vf) / args.current
    r_e96 = nearest_e96(r_ideal)
    actual_current_a = (args.vsupply - args.vf) / r_e96
    resistor_power_w = actual_current_a * actual_current_a * r_e96

    out = {
        "ok": True,
        "inputs": inputs,
        "results": {
            "r_ideal_ohm": round(r_ideal, 4),
            "r_e96_ohm": round(r_e96, 2),
            "actual_current_a": round(actual_current_a, 6),
            "resistor_power_w": round(resistor_power_w, 6),
        },
        "notes": [
            "R = (Vsupply - Vf)/I, snapped to the nearest E96 (1%) value; "
            "actual_current_a uses the snapped resistor.",
            "Resistor dissipation with margin: pick a 0402 (1/16 W) only if "
            "resistor_power_w < 0.04 W; otherwise step up to 0603 (1/10 W) or 0805 (1/8 W).",
            "Indicator LEDs are fine at 1-5 mA with modern high-efficiency parts; "
            "drive from 3.3 V logic through the resistor to GND (low-side).",
            "Typical Vf: red 1.8-2.2 V, green 2.0-2.4 V, blue/white 2.8-3.4 V "
            "- always use the datasheet value at your current.",
        ],
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
