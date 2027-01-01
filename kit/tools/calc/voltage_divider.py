#!/usr/bin/env python3
"""Resistive voltage divider calculator.

Computes Vout = Vin * R2/(R1+R2) for the classic top-R1 / bottom-R2 divider,
unloaded current, Thevenin (output) impedance, divider dissipation, and -
when a load is given - the loaded output and the loading error.

Contract (docs/CONTRACTS.md section 6):
    python voltage_divider.py --vin 5 --r1 10000 --r2 1000 [--load 100000]
Output: {"ok": true, "inputs": {...}, "results": {...}, "notes": [...]}
Exit 1 with {"ok": false, "error": {...}} on bad input.
Python 3.10+, stdlib only.
"""

import argparse
import json
import sys


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Resistive voltage divider calculator")
    p.add_argument("--vin", type=float, required=True, help="input voltage in V")
    p.add_argument("--r1", type=float, required=True, help="top resistor in ohm (Vin to Vout node)")
    p.add_argument("--r2", type=float, required=True, help="bottom resistor in ohm (Vout node to GND)")
    p.add_argument("--load", type=float, default=None,
                   help="optional load resistance in ohm from Vout to GND")
    args = p.parse_args(argv)

    inputs = {
        "vin_v": args.vin,
        "r1_ohm": args.r1,
        "r2_ohm": args.r2,
        "load_ohm": args.load,
    }

    if args.r1 <= 0 or args.r2 <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_RESISTANCE", "message": "--r1 and --r2 must be > 0"}}))
        return 1
    if args.vin <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_VIN", "message": "--vin must be > 0"}}))
        return 1
    if args.load is not None and args.load <= 0:
        print(json.dumps({"ok": False, "error": {
            "code": "BAD_LOAD", "message": "--load must be > 0 when given"}}))
        return 1

    total = args.r1 + args.r2
    vout = args.vin * args.r2 / total
    unloaded_current_a = args.vin / total
    zout_ohm = 1.0 / (1.0 / args.r1 + 1.0 / args.r2)  # R1 || R2
    power_w = args.vin * args.vin / total

    results = {
        "vout_v": round(vout, 6),
        "unloaded_current_a": round(unloaded_current_a, 9),
        "output_impedance_ohm": round(zout_ohm, 3),
        "divider_power_w": round(power_w, 6),
    }

    if args.load is not None:
        r2_parallel = 1.0 / (1.0 / args.r2 + 1.0 / args.load)
        vout_loaded = args.vin * r2_parallel / (args.r1 + r2_parallel)
        loading_error_pct = (vout - vout_loaded) / vout * 100.0 if vout != 0 else 0.0
        results["vout_loaded_v"] = round(vout_loaded, 6)
        results["loading_error_pct"] = round(loading_error_pct, 4)

    out = {
        "ok": True,
        "inputs": inputs,
        "results": results,
        "notes": [
            "Topology: Vin - R1 - Vout node - R2 - GND; Vout = Vin*R2/(R1+R2).",
            "output_impedance = R1||R2 (Thevenin); it sets how fast a bypass cap charges and "
            "how much the node sags under load.",
            "loading_error_pct = (unloaded - loaded)/unloaded*100 for the given --load; "
            "keep it under ~1% for ADC inputs or raise R1/R2 and re-check bias currents.",
            "For ADC sensing prefer a real buffer (op-amp follower) or scale R values so the "
            "divider current is >= 100x the load current.",
            "Divider dissipation appears as constant drain on the rail - on battery designs "
            "keep divider current in the uA range.",
        ],
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
