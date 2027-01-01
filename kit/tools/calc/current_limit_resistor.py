#!/usr/bin/env python3
"""Current-limiting / dropper resistor calculator (LDO or current-source style).

Given a voltage to drop (Vin - Vout) and a target current, computes the
required resistor, its dissipation, a recommended power rating with 2x
margin, and the nearest E96 value with the resulting actual current.

Typical uses: setting a constant-current load, dropper resistor for a
low-current rail, or an LDO output minimum-load resistor.

Contract (docs/CONTRACTS.md section 6):
    python current_limit_resistor.py --vin 5 --vout 3.3 --current 0.5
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
    k0 = math.floor(math.log10(value)) - 2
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
    p = argparse.ArgumentParser(description="Current-limiting resistor calculator")
    p.add_argument("--vin", type=float, required=True, help="voltage at the input of the resistor in V")
    p.add_argument("--vout", type=float, required=True, help="voltage at the output of the resistor in V")
    p.add_argument("--current", type=float, required=True, help="target current through the resistor in A")
    args = p.parse_args(argv)

    inputs = {
        "vin_v": args.vin,
        "vout_v": args.vout,
        "current_a": args.current,
    }

    if args.current <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_CURRENT", "message": "--current must be > 0"}}))
        return 1
    if args.vin <= args.vout:
        print(json.dumps({"ok": False, "error": {
            "code": "NO_HEADROOM",
            "message": "--vin must exceed --vout",
            "hint": "a dropper resistor can only reduce voltage"}}))
        return 1

    vdrop = args.vin - args.vout
    r_ideal = vdrop / args.current
    power_w = vdrop * args.current
    r_e96 = nearest_e96(r_ideal)
    actual_current_a = vdrop / r_e96

    out = {
        "ok": True,
        "inputs": inputs,
        "results": {
            "vdrop_v": round(vdrop, 6),
            "r_ideal_ohm": round(r_ideal, 4),
            "r_e96_ohm": round(r_e96, 2),
            "actual_current_a": round(actual_current_a, 6),
            "power_w": round(power_w, 6),
            "recommended_rating_w": round(2 * power_w, 4),
        },
        "notes": [
            "R = (Vin - Vout)/I; power = (Vin - Vout)*I dissipated as heat in the resistor.",
            "recommended_rating_w is 2x the dissipation (safety margin); pick a package: "
            "0402 = 1/16 W, 0603 = 1/10 W, 0805 = 1/8 W, 1206 = 1/4 W - use several in "
            "series/parallel if no single package fits.",
            "r_e96_ohm is the nearest 1% value; actual_current_a recomputes with it.",
            "A dropper resistor has poor regulation: current varies with load - use it only "
            "for fixed loads (LEDs, bias, minimum-load). For real regulation use an LDO or "
            "buck and budget ITS dissipation instead.",
            "For an LDO, the same math gives its silicon dissipation: (Vin - Vout)*I_out; "
            "check against the package thermal resistance before skipping the heatsink.",
        ],
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
