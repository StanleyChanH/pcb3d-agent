#!/usr/bin/env python3
"""Build a parametric enclosure from board.json + design.yaml with build123d.

Usage (inside the kit's uv environment):
  uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py \
      --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build \
      [--python enclosure/enclosure.py] [--formats step,stl] [--style box_lid]

Prints one JSON object: {ok, parts:[{name, role, files, bbox, volume_mm3, holes, notes}], manifest, problems}.
Exit 1 on failure. A --python script must define `build(board, design) -> list[Part]`.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


def _load_custom(path: Path):
    spec = importlib.util.spec_from_file_location("pcb3d_custom_enclosure", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load custom script {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fn = getattr(mod, "build", None)
    if not callable(fn):
        raise RuntimeError(f"{path} must define `build(board, design) -> list[Part]`")
    return fn


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", required=True)
    ap.add_argument("--design", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--python", default=None, help="custom parametric script exposing build(board, design)")
    ap.add_argument("--formats", default="step,stl")
    ap.add_argument("--style", default=None, help="override design.yaml style (box_lid | clamshell | open_frame)")
    ap.add_argument("--no-render", action="store_true", help="unused here; renders are made by render.py")
    args = ap.parse_args(argv)

    t0 = time.time()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        from pcb3d_enclosure import BUILDERS, Board, Design, Part

        board = Board.load(args.board)
        design = Design.load(args.design)
        if args.style:
            design.style = args.style
        if args.python:
            parts = _load_custom(Path(args.python))(board, design)
        else:
            parts = BUILDERS[design.style](board, design)
        if not isinstance(parts, list) or not parts or not all(isinstance(p, Part) for p in parts):
            raise RuntimeError("builder must return a non-empty list[Part]")

        formats = tuple(f.strip() for f in args.formats.split(",") if f.strip())
        manifest_parts = []
        problems = []
        for p in parts:
            files = p.export(out_dir, formats)
            bb = p.bbox()
            vol = p.volume()
            if vol <= 0:
                problems.append({"severity": "error", "msg": f"{p.name}: non-positive volume {vol:.3f} mm^3"})
            manifest_parts.append(
                {
                    "name": p.name,
                    "role": p.role,
                    "files": {k: str(v.relative_to(Path.cwd()).as_posix()) if v.is_absolute() else v.name for k, v in files.items()},
                    # POSIX separators so the manifest resolves on every OS (the build host may be Windows)
                    "file_paths": {k: Path(v).as_posix() for k, v in files.items()},
                    "bbox_mm": {"min": [round(bb[0], 3), round(bb[1], 3), round(bb[2], 3)], "max": [round(bb[3], 3), round(bb[4], 3), round(bb[5], 3)]},
                    "size_mm": [round(bb[3] - bb[0], 3), round(bb[4] - bb[1], 3), round(bb[5] - bb[2], 3)],
                    "volume_mm3": round(vol, 1),
                    "holes": p.holes,
                    "notes": p.notes,
                }
            )
        manifest = {
            "schema": "pcb3d/enclosure-manifest.v1",
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "board": str(Path(args.board).as_posix()),
            "design": str(args.design) if args.design else None,
            "style": design.style,
            "custom_script": args.python,
            "board_origin_offset_mm": list(board.offset_xy),
            "parts": manifest_parts,
            "problems": problems,
        }
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"ok": not any(p["severity"] == "error" for p in problems), "manifest": str(out_dir / "manifest.json"), "parts": manifest_parts, "problems": problems, "duration_s": round(time.time() - t0, 2)}, ensure_ascii=False))
        return 0 if not any(p["severity"] == "error" for p in problems) else 1
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": {"code": "BUILD_FAILED", "message": str(e), "type": type(e).__name__}}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
