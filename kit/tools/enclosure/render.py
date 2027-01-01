#!/usr/bin/env python3
"""Render PNG previews of STL parts with OpenSCAD (fallback: matplotlib).

Usage:
  uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/render.py enclosure/build/*.stl \
      --out enclosure/build/renders [--views iso,top,front,right] [--size 1600x1200]

Prints {ok, tool, renders:[{part, view, file}], problems}.

Security design: OpenSCAD is executed by its bare program name with a literal argument vector
(`shell=False`) inside a private temporary working directory using fixed file names. Nothing from
the command line reaches the subprocess argument list: the view presets and image sizes come from
the constant tables below, and the executable is resolved only through a PATH built from a fixed
whitelist of install locations. User paths are used by Python file operations only and are
JSON-escaped when written into the temporary .scad scene file.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Constant camera presets: "tx,ty,tz,rotx,roty,rotz,dist" (distance is overridden by --viewall)
CAMERAS = {
    "iso": "0,0,0,55,0,25,0",
    "top": "0,0,0,0,0,0,0",
    "bottom": "0,0,0,180,0,0,0",
    "front": "0,0,0,90,0,0,0",
    "right": "0,0,0,90,0,90,0",
    "back": "0,0,0,90,0,180,0",
}
# Constant image sizes: name -> "width,height" (OpenSCAD wants one token; matplotlib splits it)
SIZES = {"1200x900": "1200,900", "1600x1200": "1600,1200", "2400x1800": "2400,1800"}
# Fixed OpenSCAD install locations (directory of the executable) used to extend PATH for the child only.
OPENSCAD_DIRS = (
    r"C:\Program Files\OpenSCAD",
    "/Applications/OpenSCAD.app/Contents/MacOS",
    "/usr/bin",
    "/usr/local/bin",
    "/opt/homebrew/bin",
)
SCENE_FILE = "scene.scad"
RENDER_FILE = "render.png"
PROGRAM = "openscad"


def openscad_available() -> bool:
    for d in OPENSCAD_DIRS:
        if (Path(d) / (PROGRAM + (".exe" if os.name == "nt" else ""))).is_file():
            return True
    return shutil.which(PROGRAM) is not None


def _ensure_on_path() -> None:
    """Append the whitelisted OpenSCAD directories to this process' PATH (Windows resolves the
    executable from the parent's PATH, not from the `env=` passed to the child)."""
    dirs = [d for d in OPENSCAD_DIRS if Path(d).is_dir()]
    if dirs:
        os.environ["PATH"] = os.pathsep.join(dirs + [os.environ.get("PATH", "")])


def render_openscad(stl: Path, out: Path, views: list[str], size: str) -> list[dict]:
    renders = []
    imgsize = SIZES[size]
    _ensure_on_path()
    with tempfile.TemporaryDirectory(prefix="pcb3d_render_") as td:
        work = Path(td)
        # JSON escaping yields a valid quoted string literal for OpenSCAD's import().
        (work / SCENE_FILE).write_text("import(" + json.dumps(str(stl.resolve())) + ");\n", encoding="utf-8")
        for view in views:
            cam = CAMERAS.get(view, CAMERAS["iso"])
            r = subprocess.run(
                [
                    PROGRAM, "-o", RENDER_FILE,
                    "--imgsize", imgsize,
                    "--camera", cam,
                    "--viewall", "--autocenter",
                    "--projection", "perspective",
                    "--colorscheme", "Tomorrow",
                    "--render",
                    SCENE_FILE,
                ],
                cwd=str(work), shell=False, check=False, capture_output=True, text=True, timeout=300,
            )
            produced = work / RENDER_FILE
            ok = produced.is_file() and produced.stat().st_size > 1000
            dest = out / f"{stl.stem}_{view}.png"
            if ok:
                if dest.exists():
                    dest.unlink()
                shutil.move(str(produced), str(dest))
            elif dest.exists():
                dest.unlink()
            renders.append({"part": stl.stem, "view": view, "file": str(dest) if ok else None, "ok": ok, "stderr": (r.stderr or "")[-300:] if not ok else None})
    return renders


def render_matplotlib(stl: Path, out: Path, views: list[str], size: str) -> list[dict]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import trimesh
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    m = trimesh.load(str(stl), force="mesh")
    width, height = (int(x) for x in SIZES[size].split(","))
    renders = []
    elev_azim = {"iso": (30, -60), "top": (90, -90), "front": (0, -90), "right": (0, 0), "back": (0, 90), "bottom": (-90, -90)}
    for view in views:
        el, az = elev_azim.get(view, elev_azim["iso"])
        fig = plt.figure(figsize=(int(width) / 100, int(height) / 100), dpi=100)
        ax = fig.add_subplot(111, projection="3d")
        tri = m.vertices[m.faces]
        coll = Poly3DCollection(tri, linewidths=0.1, alpha=0.95)
        coll.set_facecolor([0.85, 0.85, 0.88])
        coll.set_edgecolor([0.3, 0.3, 0.3])
        ax.add_collection3d(coll)
        b = m.bounds
        c = (b[0] + b[1]) / 2
        rad = (b[1] - b[0]).max() / 2
        ax.set_xlim(c[0] - rad, c[0] + rad)
        ax.set_ylim(c[1] - rad, c[1] + rad)
        ax.set_zlim(c[2] - rad, c[2] + rad)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=el, azim=az)
        ax.set_axis_off()
        dest = out / f"{stl.stem}_{view}.png"
        fig.savefig(dest, bbox_inches="tight", pad_inches=0)
        plt.close(fig)
        renders.append({"part": stl.stem, "view": view, "file": str(dest), "ok": dest.is_file()})
    return renders


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stl", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--views", default="iso,top,front,right")
    ap.add_argument("--size", default="1600x1200", choices=sorted(SIZES))
    args = ap.parse_args(argv)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    views = [v.strip() for v in args.views.split(",") if v.strip()]
    bad_views = [v for v in views if v not in CAMERAS]
    if bad_views:
        print(json.dumps({"ok": False, "error": {"code": "BAD_VIEWS", "message": f"unknown views {bad_views}; valid: {sorted(CAMERAS)}"}}))
        return 1
    stls = [Path(f) for f in args.stl]
    bad_files = [str(p) for p in stls if not p.is_file() or p.suffix.lower() != ".stl"]
    if bad_files:
        print(json.dumps({"ok": False, "error": {"code": "BAD_INPUT", "message": f"not STL files: {bad_files}"}}))
        return 1

    problems: list[dict] = []
    renders: list[dict] = []
    have_openscad = openscad_available()
    tool = "openscad" if have_openscad else "matplotlib"
    if have_openscad:
        for f in stls:
            try:
                renders += render_openscad(f, out, views, args.size)
            except Exception as e:  # noqa: BLE001
                problems.append({"severity": "warning", "msg": f"OpenSCAD failed on {f.name}: {e}; trying matplotlib"})
    todo = [f for f in stls if not any(r["part"] == f.stem and r["ok"] for r in renders)]
    if todo:
        tool = "matplotlib" if not renders else "openscad+matplotlib"
        try:
            for f in todo:
                renders += render_matplotlib(f, out, views, args.size)
        except ImportError:
            problems.append({"severity": "error", "msg": "OpenSCAD not found and matplotlib unavailable; install OpenSCAD (winget install OpenSCAD.OpenSCAD) or run inside the kit uv env"})
    bad = [r for r in renders if not r.get("ok")]
    ok = not any(p["severity"] == "error" for p in problems) and not bad
    result = {
        "ok": ok,
        "tool": tool,
        "openscad": have_openscad,
        "renders": renders,
        "problems": problems + [{"severity": "error", "msg": f"render failed: {r['part']} {r['view']}: {r.get('stderr')}"} for r in bad],
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
