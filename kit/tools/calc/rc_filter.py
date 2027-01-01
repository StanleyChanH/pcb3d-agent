#!/usr/bin/env python3
"""First-order RC low-pass filter calculator.

Computes the -3 dB corner frequency fc = 1/(2*pi*R*C), the time constant,
and - when a frequency is given - the attenuation (dB) and phase (deg) of
the low-pass response at that frequency.

Contract (docs/CONTRACTS.md section 6):
    python rc_filter.py --r 1000 --c 100e-9 [--freq 1591.55]
Output: {"ok": true, "inputs": {...}, "results": {...}, "notes": [...]}
Exit 1 with {"ok": false, "error": {...}} on bad input.
Python 3.10+, stdlib only.
"""

import argparse
import json
import math
import sys


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="First-order RC low-pass filter calculator")
    p.add_argument("--r", type=float, required=True, help="resistance in ohm")
    p.add_argument("--c", type=float, required=True, help="capacitance in farad (e.g. 100e-9)")
    p.add_argument("--freq", type=float, default=None,
                   help="analysis frequency in Hz (optional)")
    args = p.parse_args(argv)

    inputs = {
        "r_ohm": args.r,
        "c_f": args.c,
        "freq_hz": args.freq,
    }

    if args.r <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_R", "message": "--r must be > 0"}}))
        return 1
    if args.c <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_C", "message": "--c must be > 0",
            "hint": "use scientific notation, e.g. --c 100e-9 for 100 nF"}}))
        return 1
    if args.freq is not None and args.freq <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_FREQ", "message": "--freq must be > 0 when given"}}))
        return 1

    tau_s = args.r * args.c
    fc_hz = 1.0 / (2.0 * math.pi * tau_s)

    results = {
        "tau_s": round(tau_s, 9),
        "fc_hz": round(fc_hz, 4),
    }

    if args.freq is not None:
        x = 2.0 * math.pi * args.freq * tau_s  # f/fc = omega*R*C
        attenuation_db = -10.0 * math.log10(1.0 + x * x)
        phase_deg = -math.degrees(math.atan(x))
        results["attenuation_db"] = round(attenuation_db, 4)
        results["phase_deg"] = round(phase_deg, 4)

    out = {
        "ok": True,
        "inputs": inputs,
        "results": results,
        "notes": [
            "First-order RC low-pass: fc = 1/(2*pi*R*C); rolloff -20 dB/decade above fc, "
            "phase -45 deg at fc.",
            "attenuation_db = -10*log10(1+(f/fc)^2); phase_deg = -atan(2*pi*f*R*C) (low-pass).",
            "Use E6/E12 capacitor values; ceramic X7R loses capacitance under DC bias - "
            "size the cap at 2x the value you calculated if the node has DC bias.",
            "Same math sizes MCU input filters and switch-debouncers; for debouncing target "
            "tau ~ 5-10x the bounce time rather than a -3 dB point.",
        ],
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
