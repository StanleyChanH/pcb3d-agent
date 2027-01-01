#!/usr/bin/env python3
"""slice_check.py -- optional printability gate: headless-slice STLs if a slicer CLI exists.

Stdlib only (CONTRACTS section 5 lists check_mesh/check_fit; this script is the optional
third gate referenced by the 3d-print-dfm skill). Usage:

    python slice_check.py enclosure/build/*.stl --out enclosure/checks/printability.json
    python slice_check.py lid.stl --slicer "C:\\Prusa\\prusa-slicer-console.exe" --timeout 600

Slicer detection order: --slicer path, else PATH lookup for prusa-slicer-console /
PrusaSlicer / orca-slicer / OrcaSlicer / bambu-studio / BambuStudio. If none is found the
gate SKIPS (a slicer is optional, so absence is not a failure):

    {"ok": true, "skipped": true, "reason": "no slicer"}   (exit 0)

When a slicer runs, each STL is sliced headless (600 s timeout per file, see --timeout)
and the report is:

    {"ok": bool, "slicer": "<exe>", "gcode_bytes": <int>,
     "estimated_filament_mm3": <float>|null, "estimated_time_s": <float>|null,
     "parts": [{"name", "gcode_bytes"}], "problems": [ ... ]}

Time/filament are parsed from gcode comment lines when present; null otherwise. Any
slicer failure (non-zero exit, no gcode produced, timeout) yields ok:false with the
stderr tail in problems. Exit codes: 0 = ok or skipped, 1 = failure.

NOTE: the exact CLI verbs differ between slicer builds and versions. PrusaSlicer uses
`<stl> --export-gcode --output <gcode>`; Bambu Studio / OrcaSlicer style builds use
`--slice 0 --export-gcode <gcode> <stl>`. The script tries each known shape until a
gcode file appears; verify the flags against your installed slicer's CLI documentation
and pass an explicit --slicer if autodetection picks the wrong binary.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_TIMEOUT_S = 600.0

# (family, candidate executable names to look up on PATH)
CANDIDATES = [
    ("prusa", ["prusa-slicer-console", "prusa-slicer-console.exe", "prusa-slicer", "PrusaSlicer"]),
    ("orca", ["orca-slicer", "orca-slicer.exe", "OrcaSlicer"]),
    ("bambu", ["bambu-studio", "bambu-studio.exe", "BambuStudio", "BambuStudio-cli"]),
]


def detect_slicer(explicit):
    """Return (family, exe) or (None, None) when no slicer CLI is available."""
    if explicit:
        exe = shutil.which(explicit) or (explicit if os.path.isfile(explicit) else None)
        if exe is None:
            return "missing", explicit
        lowered = os.path.basename(exe).lower()
        for family in ("prusa", "orca", "bambu"):
            if family in lowered:
                return family, exe
        return "unknown", exe
    for family, names in CANDIDATES:
        for name in names:
            found = shutil.which(name)
            if found:
                return family, found
    return None, None


def build_commands(family, exe, stl, gcode):
    """Known argv shapes per slicer family; tried in order until one produces a gcode."""
    prusa_shape = [exe, stl, "--export-gcode", "--output", gcode]
    bambu_shape = [exe, "--slice", "0", "--export-gcode", gcode, stl]
    if family == "prusa":
        return [prusa_shape, bambu_shape]
    if family in ("orca", "bambu"):
        return [bambu_shape, prusa_shape]
    return [prusa_shape, bambu_shape]  # unknown family: try both known shapes


def _tail(text, lines=15):
    rows = [row for row in (text or "").splitlines() if row.strip()]
    return " | ".join(rows[-lines:]) if rows else "(no output)"


def slice_one(family, exe, stl, workdir, timeout, problems):
    """Slice a single STL; returns the gcode path or None (reason appended to problems)."""
    expected = os.path.join(workdir, os.path.splitext(os.path.basename(stl))[0] + ".gcode")
    last_err = ""
    for argv in build_commands(family, exe, stl, expected):
        try:
            proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            last_err = "slicer timed out after %.0f s: %s" % (timeout, os.path.basename(exe))
            continue
        except OSError as exc:
            last_err = "cannot run slicer %s: %s" % (exe, exc)
            continue
        produced = expected if os.path.isfile(expected) and os.path.getsize(expected) > 0 else None
        if produced is None:
            # Some slicers ignore the requested output name; take any gcode in workdir.
            gcodes = sorted(glob.glob(os.path.join(workdir, "*.gcode")), key=os.path.getmtime)
            produced = gcodes[-1] if gcodes and os.path.getsize(gcodes[-1]) > 0 else None
        if proc.returncode == 0 and produced:
            return produced
        last_err = "exit=%s stderr tail: %s" % (proc.returncode, _tail(proc.stderr or proc.stdout))
    problems.append("failed to slice %s: %s" % (os.path.basename(stl), last_err))
    return None


_TIME_HMS = re.compile(
    r";\s*(?:estimated printing time[^\d\n]*|estimated total printing time[^\d\n]*"
    r"|total estimated time[^\d\n]*)\s*((?:\d+\s*(?:d|h|m|s)\s*)+)", re.IGNORECASE)
_TIME_SECONDS = re.compile(r";\s*(?:total estimated time|estimated total time)\s*(?:\(s\))?\s*=\s*([\d.]+)",
                           re.IGNORECASE)
_FILAMENT_MM3 = re.compile(r";\s*filament used\s*\[mm3\]\s*=\s*([\d.]+)", re.IGNORECASE)
_FILAMENT_CM3 = re.compile(r";\s*(?:filament used|model filament used)\s*(?:\[cm3\]|:)\s*=?\s*([\d.]+)",
                           re.IGNORECASE)


def _hms_to_seconds(text):
    total = 0.0
    matched = False
    for value, unit in re.findall(r"(\d+(?:\.\d+)?)\s*([dhms])", text, re.IGNORECASE):
        factor = {"d": 86400.0, "h": 3600.0, "m": 60.0, "s": 1.0}[unit.lower()]
        total += float(value) * factor
        matched = True
    return total if matched else None


def parse_gcode_stats(gcode_path):
    """Parse (estimated_time_s, filament_mm3) from slicer comments; (None, None) if absent."""
    time_s = None
    filament_mm3 = None
    try:
        with open(gcode_path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line.startswith(";"):
                    continue
                m = _TIME_SECONDS.search(line)
                if m:
                    time_s = float(m.group(1))
                    continue
                m = _TIME_HMS.search(line)
                if m:
                    parsed = _hms_to_seconds(m.group(1))
                    if parsed:
                        time_s = parsed  # last estimate wins (usually the most complete mode)
                m = _FILAMENT_MM3.search(line)
                if m:
                    filament_mm3 = float(m.group(1))
                else:
                    m = _FILAMENT_CM3.search(line)
                    if m:
                        filament_mm3 = max(filament_mm3 or 0.0, float(m.group(1)) * 1000.0)
    except OSError:
        pass
    return time_s, filament_mm3


def build_report(args):
    """Slice every input; returns the report dict (never raises on slicer trouble)."""
    family, exe = detect_slicer(args.slicer)
    if exe is None:
        return {"ok": True, "skipped": True, "reason": "no slicer"}

    report = {"ok": False, "slicer": exe, "gcode_bytes": 0, "estimated_filament_mm3": None,
              "estimated_time_s": None, "parts": [], "problems": []}
    problems = report["problems"]

    if family == "missing":
        problems.append("slicer not found at: %s" % exe)
        return report

    inputs = []
    for pattern in args.stl:
        matched = glob.glob(pattern)
        inputs.extend(sorted(matched) if matched else [pattern])
    missing = [p for p in inputs if not os.path.isfile(p)]
    for path in missing:
        problems.append("input file not found: %s" % path)
    inputs = [p for p in inputs if os.path.isfile(p)]

    if inputs:
        with tempfile.TemporaryDirectory(prefix="pcb3d-slice-") as workdir:
            for stl in inputs:
                gcode = slice_one(family, exe, stl, workdir, args.timeout, problems)
                if gcode is None:
                    continue
                size = os.path.getsize(gcode)
                report["gcode_bytes"] += size
                report["parts"].append({"name": os.path.splitext(os.path.basename(stl))[0],
                                        "gcode_bytes": size})
                time_s, filament_mm3 = parse_gcode_stats(gcode)
                if time_s is not None:
                    report["estimated_time_s"] = (report["estimated_time_s"] or 0.0) + time_s
                if filament_mm3 is not None:
                    report["estimated_filament_mm3"] = (report["estimated_filament_mm3"] or 0.0) + filament_mm3
    elif not missing:
        problems.append("no input STL files matched")

    if not report["parts"]:
        if report["ok"] or not problems:
            problems.append("no gcode was produced")
        report["ok"] = False
    elif not problems:
        report["ok"] = True
    else:
        problems.append("some parts failed to slice; report is partial")
    return report


def _write_report(path, report):
    """Returns an error message or None. Must happen BEFORE printing (one JSON on stdout).

    The report is only written inside the project directory (the current working directory):
    both paths are resolved first, so `..` segments or an absolute path elsewhere are refused."""
    if not path:
        return None
    try:
        root = Path.cwd().resolve()
        target = Path(path).resolve()
        if root not in target.parents:
            return "refusing to write the report outside the project directory: %s" % path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        return "cannot write report %s: %s" % (path, exc)
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Optional printability gate: headless slice STLs when a slicer CLI is available.")
    parser.add_argument("stl", nargs="+", help="STL file(s) to slice (e.g. enclosure/build/*.stl)")
    parser.add_argument("--slicer", default=None, help="explicit slicer executable path")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S,
                        help="per-file slicer timeout in seconds (default 600)")
    parser.add_argument("--out", default=None, help="write the JSON report to this path")
    args = parser.parse_args(argv)

    report = build_report(args)
    write_error = _write_report(args.out, report)
    if write_error:
        report["problems"] = report.get("problems", []) + [write_error]
        report["ok"] = False
        if "skipped" in report:
            del report["skipped"], report["reason"]
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
