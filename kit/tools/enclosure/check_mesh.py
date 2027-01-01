#!/usr/bin/env python3
"""Mesh gate for STL parts (trimesh): watertight, winding, volume, bbox vs manifest, euler info.

Usage:
  uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_mesh.py enclosure/build/*.stl \
      [--manifest enclosure/build/manifest.json] [--rules .pcb3d/kit/rules/fdm-defaults.yaml] \
      [--out enclosure/checks/mesh.json]

Prints {ok, parts:[{name, watertight, winding_consistent, volume_mm3, bbox, size, euler_number, problems}], rules}.
Exit 1 when any problem has severity "error".
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import trimesh
except ImportError:  # pragma: no cover
    print(json.dumps({"ok": False, "error": {"code": "NO_TRIMESH", "message": "trimesh missing; run through uv"}}))
    sys.exit(1)


def _load_rules(path: Path | None) -> dict:
    defaults = {"require_watertight": True, "require_positive_volume": True, "euler_number": 2, "bbox_tolerance_mm": 0.05}
    if path and path.exists():
        try:
            import yaml

            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            defaults.update({k: v for k, v in (data.get("mesh") or {}).items() if k in defaults})
        except Exception:
            pass
    return defaults


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stl", nargs="+")
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--rules", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    rules = _load_rules(Path(args.rules) if args.rules else None)
    manifest = {}
    if args.manifest and Path(args.manifest).exists():
        try:
            manifest = {p["name"]: p for p in json.loads(Path(args.manifest).read_text(encoding="utf-8")).get("parts", [])}
        except Exception:
            manifest = {}

    parts = []
    ok = True
    for f in args.stl:
        p = Path(f)
        name = p.stem
        problems: list[dict] = []
        try:
            m = trimesh.load(str(p), force="mesh")
        except Exception as e:  # noqa: BLE001
            problems.append({"severity": "error", "msg": f"cannot load STL: {e}"})
            ok = False
            parts.append({"name": name, "file": str(p), "problems": problems})
            continue
        vol = float(m.volume)
        bb = m.bounds
        size = (bb[1] - bb[0]).tolist()
        if rules["require_watertight"] and not m.is_watertight:
            problems.append({"severity": "error", "msg": f"mesh is not watertight ({len(trimesh.grouping.group_rows(m.edges_sorted, require_count=1)) if hasattr(trimesh, 'grouping') else '?'} open edges)"})
        if not m.is_winding_consistent:
            problems.append({"severity": "warning", "msg": "face winding inconsistent (normals may need repair before slicing)"})
        if rules["require_positive_volume"] and vol <= 0:
            problems.append({"severity": "error", "msg": f"non-positive volume {vol:.2f} mm^3"})
        euler = int(m.euler_number)
        # euler 2 = simple solid; through-holes lower it (2 - 2*holes). Report, don't fail.
        if rules.get("euler_number") is not None and euler != int(rules["euler_number"]):
            problems.append({"severity": "info", "msg": f"euler_number {euler} != {rules['euler_number']} (through-holes/genus; expected for parts with holes)"})
        entry = {"name": name, "file": str(p), "watertight": bool(m.is_watertight), "winding_consistent": bool(m.is_winding_consistent), "volume_mm3": round(vol, 2), "bbox": {"min": [round(float(v), 3) for v in bb[0]], "max": [round(float(v), 3) for v in bb[1]]}, "size": [round(float(v), 3) for v in size], "euler_number": euler, "triangles": int(len(m.faces)), "problems": problems}
        if name in manifest:
            mb = manifest[name]["bbox_mm"]
            tol = float(rules["bbox_tolerance_mm"])
            dev = max(abs(mb["min"][i] - float(bb[0][i])) for i in range(3)) , max(abs(mb["max"][i] - float(bb[1][i])) for i in range(3))
            entry["manifest_bbox_deviation_mm"] = round(max(dev), 4)
            if max(dev) > tol + 0.05:  # STL tessellation of curves deviates slightly; allow 0.1 mm
                problems.append({"severity": "warning", "msg": f"STL bbox deviates from manifest by {max(dev):.3f} mm (tessellation)"})
        if any(pr["severity"] == "error" for pr in problems):
            ok = False
        parts.append(entry)

    result = {"ok": ok, "rules": rules, "parts": parts}
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        result["out"] = args.out
    print(json.dumps(result, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
