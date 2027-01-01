#!/usr/bin/env python3
"""Netlist gate: compare the exported Protel2 netlist against docs/spec-nets.json expectations,
and flag structural problems (dangling nets, parts without footprint/LCSC).

Expectation file (schema `pcb3d/spec-nets.v1`), canonical form:
  {"schema": "pcb3d/spec-nets.v1", "allow_extra_nets": false,
   "nets": {"GND": ["J1-A1B12", "R1-2"], "VBUS": ["J1-A4B9", "R3-1"]},
   "stub_ok": ["TP1-1"]}
Accepted spellings: the map may be called `nets` or `expect`; a pin token may be written
`DESIGNATOR-PIN` (exactly as in the netlist) or `DESIGNATOR.PIN` — both are normalised to `DESIGNATOR-PIN`.
`stub_ok` lists pins that may form a single-pin net (matches the schematic DRC `SHOWDANDLING` exception).

Usage: netlist_check.py --netlist hardware/exports/netlist.net [--expect docs/spec-nets.json] [--out …]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, err, parse_protel2  # noqa: E402

SCHEMA = "pcb3d/spec-nets.v1"
_PIN_RE = re.compile(r"^([^.\-]+)[.\-](.+)$")


def norm_pin(tok: str) -> str:
    """'U1.1' / 'U1-1' → 'U1-1'; anything else is returned stripped."""
    t = str(tok).strip()
    m = _PIN_RE.match(t)
    return f"{m.group(1)}-{m.group(2)}" if m else t


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--netlist", required=True)
    ap.add_argument("--expect", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    p = Path(a.netlist)
    if not p.exists():
        emit(err("NO_NETLIST", f"netlist not found: {p}"), a.out)
        return 1
    nl = parse_protel2(p.read_bytes().decode("utf-8", "replace"))
    problems = []
    missing_nets, unexpected, mismatches = [], [], []
    stub_ok: set[str] = set()
    if a.expect:
        ep = Path(a.expect)
        if not ep.exists():
            emit(err("NO_EXPECT", f"expectation file not found: {ep}"), a.out)
            return 1
        exp = json.loads(ep.read_text(encoding="utf-8"))
        if exp.get("schema", SCHEMA) != SCHEMA:
            emit(err("BAD_EXPECT", f"unsupported expectation schema {exp.get('schema')}"), a.out)
            return 1
        allow_extra = bool(exp.get("allow_extra_nets", False))
        exp_nets = exp.get("nets") or exp.get("expect") or {}
        stub_ok = {norm_pin(t) for t in (exp.get("stub_ok") or [])}
    # structural checks
    dangling = []
    for n, pins in nl["nets"].items():
        if len(pins) >= 2:
            continue
        if all(f"{d}-{pn}" in stub_ok for d, pn in pins):
            problems.append({"severity": "info", "rule": "NET-STUB", "msg": f"net {n} is a declared stub ({pins[0][0]}-{pins[0][1]})"})
            continue
        dangling.append({"net": n, "pins": [f"{d}-{pn}" for d, pn in pins]})
    if dangling:
        problems.append({"severity": "warning", "rule": "NET-DANGLING", "msg": f"{len(dangling)} net(s) with a single pin (not declared in stub_ok)", "data": dangling})
    no_fp = [c["designator"] for c in nl["components"] if not c.get("footprint")]
    if no_fp:
        problems.append({"severity": "error", "rule": "NET-FOOTPRINT", "msg": f"components without footprint: {no_fp}"})
    no_lcsc = [c["designator"] for c in nl["components"] if not c.get("Supplier Part")]
    if no_lcsc:
        problems.append({"severity": "warning", "rule": "NET-LCSC", "msg": f"components without LCSC number: {no_lcsc}"})
    if a.expect:
        for name, pins in exp_nets.items():
            if name not in nl["nets"]:
                missing_nets.append(name)
                continue
            got = {f"{d}-{pn}" for d, pn in nl["nets"][name]}
            want = {norm_pin(t) for t in pins}
            if got != want:
                mismatches.append({"net": name, "missing": sorted(want - got), "extra": sorted(got - want)})
        for name in nl["nets"]:
            if name not in exp_nets and not allow_extra:
                unexpected.append(name)
        if missing_nets:
            problems.append({"severity": "error", "rule": "NET-MISSING", "msg": f"expected nets missing: {missing_nets}"})
        if mismatches:
            problems.append({"severity": "error", "rule": "NET-PINS", "msg": f"{len(mismatches)} net(s) differ from the expectation", "data": mismatches})
        if unexpected:
            problems.append({"severity": "error" if not allow_extra else "info", "rule": "NET-EXTRA", "msg": f"unexpected nets: {unexpected}"})
    result = {
        "ok": not any(x["severity"] == "error" for x in problems),
        "file": str(p),
        "components": len(nl["components"]),
        "nets": len(nl["nets"]),
        "dangling_nets": [d["net"] for d in dangling],
        "missing_nets": missing_nets,
        "unexpected_nets": unexpected,
        "pin_mismatches": mismatches,
        "expectation": str(a.expect) if a.expect else None,
        "net_pins": {n: sorted(f"{d}-{p}" for d, p in pins) for n, pins in nl["nets"].items()},
        "problems": problems,
    }
    emit(result, a.out)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
