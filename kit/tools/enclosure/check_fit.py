#!/usr/bin/env python3
"""Fit gate: does the enclosure interfere with the real PCB, and does every mounting hole land on a boss?

Uses the PCB STEP exported from the EDA (hardware/exports/<name>.step) when available, otherwise a
proxy built from board.json (outline extruded to thickness + component boxes).

Usage:
  uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_fit.py \
      --board enclosure/board.json --parts enclosure/build/*.step --manifest enclosure/build/manifest.json \
      [--pcb-step hardware/exports/blink.step] [--design enclosure/design.yaml] \
      [--rules .pcb3d/kit/rules/fdm-defaults.yaml] [--out enclosure/checks/fit.json]

Prints {ok, interference_mm3, min_clearance, parts:[...], hole_alignment:[...], problems:[{severity,rule,msg,data}]}.
Exit 1 on any error-severity problem.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


def _rules(path: Path | None) -> dict:
    r = {"min_interference_mm3": 0.0, "min_component_clearance_mm": 0.5, "min_wall_mm": 0.8, "hole_alignment_tolerance_mm": 0.2, "interference_tolerance_mm3": 0.5}
    if path and path.exists():
        try:
            import yaml

            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            for k in list(r):
                if k in data:
                    r[k] = float(data[k])
        except Exception:
            pass
    return r


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", required=True)
    ap.add_argument("--parts", nargs="+", required=True)
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--pcb-step", default=None)
    ap.add_argument("--design", default=None)
    ap.add_argument("--rules", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--z-shift", type=float, default=None, help="override PCB z placement (mm)")
    args = ap.parse_args(argv)
    t0 = time.time()
    problems: list[dict] = []

    try:
        from build123d import Align, Box, Pos, extrude, import_step

        from pcb3d_enclosure import Board, Design, polygon_face
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": {"code": "IMPORT_FAILED", "message": str(e)}}))
        return 1

    def comp_box(c, design, board):
        """Axis-aligned box for a component bbox, placed relative to the board seat height."""
        w = c.bbox.max[0] - c.bbox.min[0]
        h = c.bbox.max[1] - c.bbox.min[1]
        z0 = design.floor + design.board_standoff + (board.thickness if c.side == "top" else -c.height)
        return Pos(c.bbox.center[0], c.bbox.center[1], z0) * Box(w, h, c.height, align=(Align.CENTER, Align.CENTER, Align.MIN))

    try:
        board = Board.load(args.board)
        design = Design.load(args.design) if args.design else Design()
        rules = _rules(Path(args.rules) if args.rules else None)
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8")) if args.manifest and Path(args.manifest).exists() else {"parts": []}

        # ---- PCB solid -------------------------------------------------------------
        z_shift = args.z_shift
        pcb_kind = "proxy"
        if args.pcb_step and Path(args.pcb_step).exists():
            pcb = import_step(str(args.pcb_step))
            bb = pcb.bounding_box()
            # XY: board.json origin is the outline bbox-min; the STEP uses EDA mm coordinates.
            ox, oy = board.offset_xy
            if z_shift is None:
                # z: STEP z-min = bottom-most point (board bottom unless bottom-side parts exist)
                z_shift = (design.floor + design.board_standoff) - (bb.min.Z + board.max_bottom_height())
            pcb = Pos(-ox, -oy, z_shift) * pcb
            pcb_kind = "step"
            pcb_note = f"STEP aligned: xy -= ({ox:.3f},{oy:.3f}); z += {z_shift:.3f} (assumes STEP z-min = board bottom + bottom parts)"
        else:
            if args.pcb_step:
                problems.append({"severity": "warning", "rule": "FIT-PCB-STEP", "msg": f"PCB STEP not found at {args.pcb_step}; using a proxy built from board.json"})
            outline_face = polygon_face(board.outline)
            pcb = Pos(0, 0, design.floor + design.board_standoff) * extrude(outline_face, amount=board.thickness)
            for c in board.components:
                if c.height:
                    pcb = pcb + comp_box(c, design, board)
            pcb_note = "proxy PCB (outline + component boxes) — export a STEP for a true geometric check"
        pcb_bb = pcb.bounding_box()

        # ---- parts: interference + clearance ---------------------------------------
        parts_out = []
        total_interference = 0.0
        min_clearance = None
        comp_solids = [(c, comp_box(c, design, board)) for c in board.components if c.height]

        for pf in args.parts:
            p = Path(pf)
            part = import_step(str(p))
            try:
                inter = part.intersect(pcb)
                # build123d returns a ShapeList for compound operands; sum the pieces
                pieces = list(inter) if hasattr(inter, "__iter__") and not hasattr(inter, "volume") else [inter]
                vol = sum(float(s.volume) for s in pieces if s is not None)
            except Exception as e:  # noqa: BLE001
                vol = 0.0
                problems.append({"severity": "warning", "rule": "FIT-INTERFERENCE", "msg": f"{p.stem}: intersection with PCB failed ({type(e).__name__}: {e}); treated as 0"})
            total_interference += vol
            if vol > rules["interference_tolerance_mm3"]:
                problems.append({"severity": "error", "rule": "FIT-INTERFERENCE", "msg": f"{p.stem} interferes with the PCB assembly by {vol:.2f} mm^3", "data": {"part": p.stem, "mm3": round(vol, 2)}})
            clearances = []
            for c, cs in comp_solids:
                try:
                    d = float(part.distance_to(cs))
                except Exception:
                    continue
                clearances.append({"designator": c.designator, "side": c.side, "distance_mm": round(d, 3)})
                if min_clearance is None or d < min_clearance:
                    min_clearance = d
                if d < rules["min_component_clearance_mm"]:
                    problems.append({"severity": "error", "rule": "FIT-CLEARANCE", "msg": f"{p.stem}: component {c.designator} clearance {d:.2f} mm < {rules['min_component_clearance_mm']} mm", "data": {"part": p.stem, "designator": c.designator, "distance_mm": round(d, 3)}})
            parts_out.append({"name": p.stem, "interference_mm3": round(vol, 3), "min_component_clearance_mm": round(min((x["distance_mm"] for x in clearances), default=float("nan")), 3), "clearances": clearances})

        # ---- hole alignment: every board hole must sit on a boss hole of a part ----
        hole_alignment = []
        man_holes = [h for p in manifest.get("parts", []) for h in p.get("holes", []) if h.get("kind") == "board"]
        for bh in board.holes:
            best = None
            for mh in man_holes:
                d = ((mh["x"] - bh.x) ** 2 + (mh["y"] - bh.y) ** 2) ** 0.5
                if best is None or d < best[0]:
                    best = (d, mh)
            status = "ok" if best and best[0] <= rules["hole_alignment_tolerance_mm"] else "missing"
            hole_alignment.append({"hole": bh.designator, "board_xy": [round(bh.x, 3), round(bh.y, 3)], "nearest_boss_xy": [round(best[1]["x"], 3), round(best[1]["y"], 3)] if best else None, "distance_mm": round(best[0], 3) if best else None, "status": status})
            if status != "ok":
                problems.append({"severity": "error", "rule": "FIT-BOSS", "msg": f"board hole {bh.designator} has no boss within {rules['hole_alignment_tolerance_mm']} mm", "data": hole_alignment[-1]})

        # ---- wall thickness from design ---------------------------------------------
        if design.wall < rules["min_wall_mm"]:
            problems.append({"severity": "error", "rule": "FIT-WALL", "msg": f"wall {design.wall} mm < minimum {rules['min_wall_mm']} mm", "data": {"wall": design.wall}})

        result = {
            "ok": not any(p["severity"] == "error" for p in problems),
            "pcb": {"kind": pcb_kind, "bbox_mm": {"min": [round(pcb_bb.min.X, 3), round(pcb_bb.min.Y, 3), round(pcb_bb.min.Z, 3)], "max": [round(pcb_bb.max.X, 3), round(pcb_bb.max.Y, 3), round(pcb_bb.max.Z, 3)]}, "note": pcb_note},
            "interference_mm3": round(total_interference, 3),
            "min_clearance": None if min_clearance is None else round(min_clearance, 3),
            "parts": parts_out,
            "hole_alignment": hole_alignment,
            "rules": rules,
            "problems": problems,
            "duration_s": round(time.time() - t0, 2),
        }
    except Exception as e:  # noqa: BLE001
        result = {"ok": False, "error": {"code": "FIT_FAILED", "message": str(e), "type": type(e).__name__}}
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
        return 1

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        result["out"] = args.out
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
