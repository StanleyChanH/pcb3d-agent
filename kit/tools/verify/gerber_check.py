#!/usr/bin/env python3
"""Gerber gate: read the Gerber/Excellon package directly (independent of the EDA) and check it against a
JLC capability profile — layers present, outline closed, min trace, drill census, copper/holes vs the edge,
board size. Standard library only.

Usage: gerber_check.py --gerber hardware/fab/board_Gerber.zip [--rules rules/jlc-capabilities.yaml]
                      [--profile standard_2layer] [--expect-layers 2] [--out …]

Gerber dialect handled (EasyEDA Pro/LCEDA "one-click" export, and the common X2 subset):
  `%FSLAX45Y45*%` 4 integer + 5 decimal digits, `%MOMM*%`, `%ADD10C,0.254*%` / `R,0.8X0.8` / `O,1.2X1.6`,
  `G54D10*` aperture select, `G01X…Y…D01*` draws on one line, D02 move, D03 flash.
Excellon: `;TYPE=PLATED|NON_PLATED` comment header, `METRIC,LZ,0000.00000`, decimal coordinates, G85 slots.
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, err, load_rules, profile_limits  # noqa: E402

COPPER = {"GTL": "top", "GBL": "bottom", "G1": "inner1", "G2": "inner2", "G3": "inner3", "G4": "inner4", "GTS": "top_mask", "GBS": "bottom_mask", "GTO": "top_silk", "GBO": "bottom_silk", "GTP": "top_paste", "GBP": "bottom_paste"}
COPPER_LAYERS = ("top", "bottom", "inner1", "inner2", "inner3", "inner4")
OUTLINE_EXT = ("GKO", "GM1", "GML", "GOUT")


def _name(info: zipfile.ZipInfo) -> str:
    if info.flag_bits & 0x800:
        return info.filename
    try:
        return info.filename.encode("cp437").decode("utf-8")
    except Exception:
        return info.filename


def _fmt(text: str) -> tuple[int, int, str]:
    """(integer digits, decimal digits, unit) from %FSLAXnmYnm*% / %MOxx*%."""
    m = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", text)
    lead = int(m.group(1)) if m else 4
    dec = int(m.group(2)) if m else 6
    unit = "inch" if re.search(r"%MOIN\*%", text) else "mm"
    return lead, dec, unit


def _opt_float(v):
    """Rule value → float or None (hand-edited YAML may hold a string)."""
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def parse_gerber(text: str) -> dict:
    """Return apertures {dcode: {type,size_mm,dims_mm}}, draw segments, flashes, extents (mm)."""
    lead, dec, unit = _fmt(text)
    scale = 25.4 if unit == "inch" else 1.0
    div = 10 ** dec
    apers: dict[int, dict] = {}
    for m in re.finditer(r"%ADD(\d+)([A-Za-z]),?([^*]*)\*%", text):
        d = int(m.group(1))
        kind = m.group(2).upper()
        params = [p.strip() for p in re.split("[xX]", m.group(3)) if p.strip()]
        try:
            nums = [float(p) for p in params]
        except ValueError:
            continue
        if kind == "C":
            size = nums[0]
        elif kind in ("R", "O"):
            size = min(nums[0], nums[1])
        else:  # P (polygon) / M (macro): outer diameter or first parameter
            size = nums[0] if nums else 0.0
        apers[d] = {"type": kind, "size_mm": size * scale, "dims_mm": [n * scale for n in nums]}
    cur = None
    x = y = 0.0
    segments: list[tuple[float, float, float, float, int]] = []
    seg_sections: list[str] = []
    flashes: list[tuple[float, float, int]] = []
    flash_sections: list[str] = []
    xs: list[float] = []
    ys: list[float] = []
    arcs = 0
    section = None  # EasyEDA Pro writes "G04 <Section> Start*" / "G04 <Section> End*" blocks
    copper_areas = None
    sec_re = re.compile(r"^G04\s+(.+?)\s+(Start|End)\*\s*$", re.I)
    ca_re = re.compile(r"^G04\s+Copper Areas:\s*(\d+)\*", re.I)

    def coord(tok: str) -> float:
        return int(tok) / div * scale

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("G04"):
            m = ca_re.match(line)
            if m:
                copper_areas = int(m.group(1))
                continue
            m = sec_re.match(line)
            if m:
                section = m.group(1) if m.group(2).upper() == "START" else None
            continue
        if line.startswith("%"):
            continue
        dm = re.search(r"D0*(\d+)\*\s*$", line)
        op = int(dm.group(1)) if dm else None
        cm = re.search(r"(?:G0?[123])?X(-?\d+)?(?:Y(-?\d+)?)?", line)
        has_xy = cm is not None and (cm.group(1) or cm.group(2))
        if op is not None and op >= 10:
            cur = op  # G54D10* / D10*
            continue
        if not has_xy:
            continue
        nx = coord(cm.group(1)) if cm.group(1) else x
        ny = coord(cm.group(2)) if cm.group(2) else y
        if op == 3:
            flashes.append((nx, ny, cur))
            flash_sections.append(section)
            xs.append(nx)
            ys.append(ny)
        elif op == 1 and cur in apers:
            if raw.startswith(("G02", "G03", "G2", "G3")):
                arcs += 1
            segments.append((x, y, nx, ny, cur))
            seg_sections.append(section)
            xs.append(nx)
            ys.append(ny)
        elif op is None and cur is None:
            pass
        if op in (1, 2, 3):
            x, y = nx, ny

    def radius(d):
        return apers.get(d, {}).get("size_mm", 0.0) / 2 if d else 0.0

    # extents: centreline of all coordinates, plus the reach of each object's own aperture (tracks use
    # their line width, flashes their size) — a layer-wide maximum aperture would overstate the extents
    raw = {"min_x": round(min(xs), 4), "max_x": round(max(xs), 4), "min_y": round(min(ys), 4), "max_y": round(max(ys), 4)} if xs and ys else None
    reach = [(x, y, radius(d)) for x, y, d in flashes] + [(x1, y1, radius(d)) for x1, y1, x2, y2, d in segments] + [(x2, y2, radius(d)) for x1, y1, x2, y2, d in segments]
    ext = {"min_x": round(min(x - r for x, _, r in reach), 4), "max_x": round(max(x + r for x, _, r in reach), 4), "min_y": round(min(y - r for _, y, r in reach), 4), "max_y": round(max(y + r for _, y, r in reach), 4)} if reach else None
    min_draw = min((apers[d]["size_mm"] for *_, d in segments if d in apers), default=None)
    # tracks only (pour outlines are drawn with the pour's border width, pads are flashes)
    track_widths = [apers[d]["size_mm"] for (x1, y1, x2, y2, d), s in zip(segments, seg_sections) if d in apers and (s is None or "track" in s.lower())]
    min_track = min(track_widths) if track_widths else min_draw
    return {"apertures": apers, "min_draw_mm": min_draw, "min_track_mm": min_track, "extents_mm": ext, "centerline_extents_mm": raw, "unit": unit, "segments": segments, "seg_sections": seg_sections, "flashes": flashes, "flash_sections": flash_sections, "arcs": arcs, "format": f"{lead}.{dec}", "copper_areas": copper_areas, "sections": sorted({s for s in seg_sections + flash_sections if s})}


def _orient(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_seg(a, b, p) -> bool:
    return min(a[0], b[0]) - 1e-9 <= p[0] <= max(a[0], b[0]) + 1e-9 and min(a[1], b[1]) - 1e-9 <= p[1] <= max(a[1], b[1]) + 1e-9


def _seg_intersect(p1, p2, p3, p4) -> bool:
    d1, d2, d3, d4 = _orient(p3, p4, p1), _orient(p3, p4, p2), _orient(p1, p2, p3), _orient(p1, p2, p4)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and 0 not in (d1, d2, d3, d4):
        return True
    return (d1 == 0 and _on_seg(p3, p4, p1)) or (d2 == 0 and _on_seg(p3, p4, p2)) or (d3 == 0 and _on_seg(p1, p2, p3)) or (d4 == 0 and _on_seg(p1, p2, p4))


def _pt_seg(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    ex, ey = a[0] + t * dx - p[0], a[1] + t * dy - p[1]
    return (ex * ex + ey * ey) ** 0.5


def _seg_seg(a, b, c, d) -> float:
    if _seg_intersect(a, b, c, d):
        return 0.0
    return min(_pt_seg(a, c, d), _pt_seg(b, c, d), _pt_seg(c, a, b), _pt_seg(d, a, b))


def _point_in_poly(pt, poly) -> bool:
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xin:
                inside = not inside
    return inside


def contours_from_segments(segments) -> tuple[list[list[tuple[float, float]]], int]:
    """Chain segments into closed contours (even-odd: inner contours are cutouts). Returns (contours, open_ends)."""
    adj: dict[tuple, set] = defaultdict(set)
    for x1, y1, x2, y2, _ in segments:
        a, b = (round(x1, 4), round(y1, 4)), (round(x2, 4), round(y2, 4))
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    open_ends = sum(1 for n, nb in adj.items() if len(nb) != 2)
    contours: list[list[tuple[float, float]]] = []
    seen: set = set()
    for start in list(adj):
        if start in seen or len(adj[start]) != 2:
            continue
        loop = [start]
        seen.add(start)
        prev, cur = None, start
        while True:
            nxt = next((n for n in adj[cur] if n != prev), None)
            if nxt is None or nxt == start:
                break
            loop.append(nxt)
            seen.add(nxt)
            prev, cur = cur, nxt
        contours.append(loop)
    return contours, open_ends


def _dist_to_contours(p, contours) -> float:
    best = float("inf")
    for poly in contours:
        n = len(poly)
        for i in range(n):
            best = min(best, _pt_seg(p, poly[i], poly[(i + 1) % n]))
    return best


def _inside(pt, contours) -> bool:
    return sum(1 for poly in contours if _point_in_poly(pt, poly)) % 2 == 1


def parse_excellon(text: str) -> dict:
    """Return {metric, plated, tools {T01: mm}, hits, hits_by_tool, positions [(x,y,tool)], slots}."""
    head = text[: text.find("%")] if "%" in text else text[:2000]
    metric = bool(re.search(r"(?i)METRIC", head)) or not bool(re.search(r"(?i)INCH", head))
    plated = None
    tm = re.search(r";\s*TYPE\s*=\s*(PLATED|NON_PLATED|NPTH|PTH)", text[:400], re.I)
    if tm:
        plated = tm.group(1).upper() in ("PLATED", "PTH")
    fm = re.search(r"(?im)^(?:METRIC|INCH)[,;\s]*(?:LZ|TZ|D)?[,;\s]*(\d+)\.(\d+)", text)
    dec = int(fm.group(2)) if fm else None
    tools = {int(m.group(1)): float(m.group(2)) for m in re.finditer(r"(?m)^T(\d+)C([\d.]+)", text)}
    scale = 1.0 if metric else 25.4
    cur = None
    hits = 0
    slots = 0
    hits_by_tool: dict[str, int] = defaultdict(int)
    positions: list[tuple[float, float, str]] = []

    def coord(tok: str) -> float:
        if "." in tok:
            return float(tok) * scale
        return int(tok) / (10 ** (dec if dec is not None else 5)) * scale

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith(("M48", "%", "G05", "G90", "M30", "G81", "G00", "G93")):
            continue
        if re.match(r"^T\d+C[\d.]+$", line):  # tool definition, not a selection
            continue
        tsel = re.match(r"^T(\d+)$", line)
        if tsel:
            cur = int(tsel.group(1))
            continue
        tm2 = re.match(r"^T(\d+)", line)
        if tm2 and cur is None:
            cur = int(tm2.group(1))
        cm = re.match(r"^(?:G85)?X(-?[\d.]+)Y(-?[\d.]+)(?:G85X(-?[\d.]+)Y(-?[\d.]+))?", line)
        if not cm or cur is None:
            continue
        x, y = coord(cm.group(1)), coord(cm.group(2))
        hits += 1
        if cm.group(3):  # slot (G85): report the mid-point so it matches the pad flash
            x, y = (x + coord(cm.group(3))) / 2, (y + coord(cm.group(4))) / 2
            slots += 1
        hits_by_tool[f"T{cur:02d}"] += 1
        positions.append((x, y, f"T{cur:02d}"))
    sizes = [d * scale for d in tools.values()]
    return {
        "metric": metric,
        "plated": plated,
        "tools": {f"T{k:02d}": round(v * scale, 5) for k, v in tools.items()},
        "min_mm": min(sizes) if sizes else None,
        "max_mm": max(sizes) if sizes else None,
        "hits": hits,
        "slots": slots,
        "hits_by_tool": dict(hits_by_tool),
        "positions": positions,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gerber", required=True)
    ap.add_argument("--rules", default=None)
    ap.add_argument("--profile", default=None)
    ap.add_argument("--expect-layers", type=int, default=None, help="copper layers the design claims (board.json copperLayers)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    zp = Path(a.gerber)
    if not zp.exists():
        emit(err("NO_GERBER", f"Gerber zip not found: {zp}"), a.out)
        return 1
    rules = load_rules(a.rules)
    profile_name = a.profile or rules.get("default_profile") or "standard_2layer"
    lim = profile_limits(rules, profile_name)
    hole_edge_min = _opt_float((rules.get("board") or {}).get("hole_to_edge_mm")) or 0.3
    problems, notes = [], []
    layers: dict[str, dict] = {}
    drills: list[dict] = []
    outline = None
    copper: dict[str, dict] = {}
    files: list[str] = []
    try:
        with zipfile.ZipFile(zp) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                name = _name(info)
                files.append(name)
                ext = name.rsplit(".", 1)[-1].upper() if "." in name else ""
                text = z.read(info).decode("utf-8", "replace")
                if ext in COPPER:
                    g = parse_gerber(text)
                    layers[COPPER[ext]] = {"file": name, "min_draw_mm": g["min_draw_mm"], "min_track_mm": g["min_track_mm"], "apertures": len(g["apertures"]), "draws": len(g["segments"]), "flashes": len(g["flashes"]), "arcs": g["arcs"], "copper_areas": g["copper_areas"], "sections": g["sections"], "extents_mm": g["extents_mm"]}
                    if COPPER[ext] in COPPER_LAYERS:
                        copper[COPPER[ext]] = g
                elif ext in OUTLINE_EXT and outline is None:
                    outline = {"file": name, **parse_gerber(text)}
                elif re.search(r"(?im)^M48", text[:600]) or ";TYPE=" in text[:200]:
                    d = parse_excellon(text)
                    d["file"] = name
                    drills.append(d)
    except zipfile.BadZipFile:
        emit(err("BAD_ZIP", f"{zp} is not a zip"), a.out)
        return 1

    if "top" not in layers:
        problems.append({"severity": "error", "rule": "GER-LAYER", "msg": "no top copper layer (GTL) in package"})
    if "bottom" not in layers:
        problems.append({"severity": "error", "rule": "GER-LAYER", "msg": "no bottom copper layer (GBL) in package"})
    inner = [k for k in layers if k.startswith("inner")]
    if a.expect_layers:
        want_inner = a.expect_layers - 2
        if len(inner) < want_inner:
            problems.append({"severity": "error", "rule": "GER-LAYER", "msg": f"design has {a.expect_layers} copper layers but the package has only {len(inner)} inner layer file(s)"})
        elif len(inner) > want_inner:
            problems.append({"severity": "error", "rule": "GER-LAYER", "msg": f"design has {a.expect_layers} copper layers but the package has {len(inner)} inner layer file(s)"})
    if not any(k.endswith("_mask") for k in layers):
        problems.append({"severity": "error", "rule": "GER-LAYER", "msg": "no solder mask layer (GTS/GBS) in package"})

    contours, open_ends, board = [], 0, None
    if not outline or not outline["segments"]:
        problems.append({"severity": "error", "rule": "GER-OUTLINE", "msg": "no board outline layer (GKO/GM1) with geometry"})
    else:
        contours, open_ends = contours_from_segments(outline["segments"])
        if open_ends:
            problems.append({"severity": "error", "rule": "GER-OUTLINE-OPEN", "msg": f"board outline is not closed ({open_ends} open end(s) in {outline['file']})", "data": {"open_ends": open_ends}})
        if not contours:
            problems.append({"severity": "error", "rule": "GER-OUTLINE", "msg": "outline layer has no closed contour"})
        elif len(contours) > 1:
            notes.append(f"outline has {len(contours)} contours (outer + cutouts), even-odd rule applied")
        ext = outline["centerline_extents_mm"]
        board = {"w_mm": round(ext["max_x"] - ext["min_x"], 3), "h_mm": round(ext["max_y"] - ext["min_y"], 3), "min_x": ext["min_x"], "min_y": ext["min_y"], "max_x": ext["max_x"], "max_y": ext["max_y"]} if ext else None
        if board and lim["known"]:
            if board["w_mm"] < lim["min_w_mm"] or board["h_mm"] < lim["min_h_mm"]:
                problems.append({"severity": "error", "rule": "JLC-SIZE", "msg": f"board {board['w_mm']}×{board['h_mm']} mm below minimum size {lim['min_w_mm']}×{lim['min_h_mm']}"})
            if board["w_mm"] > lim["max_w_mm"] or board["h_mm"] > lim["max_h_mm"]:
                problems.append({"severity": "error", "rule": "JLC-SIZE", "msg": f"board {board['w_mm']}×{board['h_mm']} mm above maximum size {lim['max_w_mm']}×{lim['max_h_mm']} (profile {profile_name})"})

    min_trace = None
    for lname, g in copper.items():
        if g["min_track_mm"] is not None:
            min_trace = g["min_track_mm"] if min_trace is None else min(min_trace, g["min_track_mm"])
    if min_trace is not None and lim["min_trace_mm"] and min_trace < lim["min_trace_mm"]:
        problems.append({"severity": "error", "rule": "JLC-TRACE", "msg": f"min trace {min_trace:.3f} mm < {lim['min_trace_mm']} mm", "data": {"min_trace_mm": min_trace}})

    # copper vs outline (true geometry: flashes and draws against the outline contours)
    copper_edge = None
    if contours and copper:
        edge_lim = lim["copper_to_edge_mm"]
        best = (float("inf"), None, None)
        outside = []
        for lname, g in copper.items():
            for x, y, d in g["flashes"]:
                r = g["apertures"].get(d, {}).get("size_mm", 0) / 2
                if not _inside((x, y), contours):
                    outside.append({"layer": lname, "x": round(x, 3), "y": round(y, 3), "aperture": f"D{d}"})
                    continue
                dist = _dist_to_contours((x, y), contours) - r
                if dist < best[0]:
                    best = (dist, lname, {"kind": "pad/flash", "x": round(x, 3), "y": round(y, 3), "aperture": f"D{d}"})
            for x1, y1, x2, y2, d in g["segments"]:
                w = g["apertures"].get(d, {}).get("size_mm", 0)
                dist = min(_seg_seg((x1, y1), (x2, y2), poly[i], poly[(i + 1) % len(poly)]) for poly in contours for i in range(len(poly))) - w / 2
                if dist < best[0]:
                    best = (dist, lname, {"kind": "track/pour", "from": [round(x1, 3), round(y1, 3)], "to": [round(x2, 3), round(y2, 3)], "aperture": f"D{d}"})
        copper_edge = {"min_mm": None if best[1] is None else round(best[0], 4), "layer": best[1], "item": best[2], "limit_mm": edge_lim}
        if outside:
            problems.append({"severity": "error", "rule": "GER-COPPER-OUTSIDE", "msg": f"{len(outside)} copper pad(s) outside the board outline", "data": outside[:10]})
        if best[1] is not None and best[0] < edge_lim:
            sev = "error" if best[0] < edge_lim * 0.5 else "warning"
            problems.append({"severity": sev, "rule": "GER-COPPER-EDGE", "msg": f"copper on {best[1]} is {best[0]:.3f} mm from the board edge (< {edge_lim} mm)", "data": best[2]})

    # drills
    if not drills:
        problems.append({"severity": "info", "rule": "GER-DRILL", "msg": "no Excellon drill file (board has no holes?)"})
    for d in drills:
        if d["min_mm"] is not None and lim["min_drill_mm"] and d["min_mm"] < lim["min_drill_mm"]:
            problems.append({"severity": "error", "rule": "JLC-DRILL", "msg": f"{d['file']}: min drill {d['min_mm']:.3f} mm < {lim['min_drill_mm']} mm"})
        elif d["min_mm"] is not None and lim["preferred_drill_mm"] and d["min_mm"] < lim["preferred_drill_mm"]:
            problems.append({"severity": "warning", "rule": "JLC-DRILL-PREFERRED", "msg": f"{d['file']}: min drill {d['min_mm']:.3f} mm below preferred {lim['preferred_drill_mm']} mm"})
        if contours and d["positions"]:
            out = [(x, y, t) for x, y, t in d["positions"] if not _inside((x, y), contours)]
            if out:
                problems.append({"severity": "error", "rule": "GER-DRILL-OUTSIDE", "msg": f"{d['file']}: {len(out)} hole(s) outside the board outline", "data": [{"x": round(x, 3), "y": round(y, 3), "tool": t} for x, y, t in out[:10]]})
            tight = []
            for x, y, t in d["positions"]:
                dist = _dist_to_contours((x, y), contours) - d["tools"].get(t, 0) / 2
                if dist < hole_edge_min:
                    tight.append({"x": round(x, 3), "y": round(y, 3), "tool": t, "clearance_mm": round(dist, 3)})
            if tight:
                problems.append({"severity": "error", "rule": "GER-DRILL-EDGE", "msg": f"{d['file']}: {len(tight)} hole(s) with < {hole_edge_min} mm to the board edge", "data": tight[:10]})
    vias = [d for d in drills if "via" in Path(d["file"]).name.lower()]
    pth = [d for d in drills if re.search(r"(?i)pth.*through(?!.*via)", Path(d["file"]).name) and "via" not in Path(d["file"]).name.lower() and d.get("plated") is not False]
    if vias and pth:
        pth_set = {(round(x, 3), round(y, 3), t) for x, y, t in pth[0]["positions"]}
        dup = sum(1 for x, y, t in vias[0]["positions"] if (round(x, 3), round(y, 3), t) in pth_set)
        if dup:
            notes.append(f"{vias[0]['file']}: {dup}/{len(vias[0]['positions'])} via hits are also present in {pth[0]['file']} (EDA export convention; the JLCPCB Gerber viewer merges duplicate hits — verify the drill count in its preview)")

    # annular ring of every plated hole that coincides with a copper flash (vias and PTH pads):
    # ring = (smallest copper pad across layers − finished drill) / 2 — the native DRC does not expose it
    rings = None
    flashes_by_pos: dict[tuple, dict] = {}
    for lname, g in copper.items():
        for x, y, d in g["flashes"]:
            size = g["apertures"].get(d, {}).get("size_mm")
            if size:
                flashes_by_pos.setdefault((round(x, 3), round(y, 3)), {})[lname] = size
    ring_items = []
    seen_holes: set = set()
    for d in drills:
        if d.get("plated") is False:
            continue  # NPTH needs no annular ring
        for x, y, t in d["positions"]:
            key = (round(x, 3), round(y, 3), d["tools"].get(t))
            if key in seen_holes:
                continue  # the same via is listed in both PTH files
            seen_holes.add(key)
            drill_d = d["tools"].get(t)
            fl = flashes_by_pos.get((round(x, 3), round(y, 3)))
            if not fl or not drill_d:
                continue
            pad = min(fl.values())
            ring_items.append({"ring_mm": round((pad - drill_d) / 2, 4), "pad_mm": round(pad, 4), "drill_mm": round(drill_d, 4), "x": round(x, 3), "y": round(y, 3), "layers": sorted(fl)})
    if ring_items:
        worst = min(ring_items, key=lambda r: r["ring_mm"])
        rings = {"min_mm": worst["ring_mm"], "item": worst, "count": len(ring_items), "limit_mm": None, "recommended_mm": None}
        prof_rules = (rules.get("profiles") or {}).get(profile_name) or {}
        min_ring = _opt_float(prof_rules.get("min_annular_ring_mm"))
        rec_ring = _opt_float(prof_rules.get("recommended_annular_ring_mm"))
        rings["limit_mm"] = min_ring
        rings["recommended_mm"] = rec_ring
        if min_ring and worst["ring_mm"] < min_ring:
            problems.append({"severity": "error", "rule": "GER-ANNULAR-RING", "msg": f"annular ring {worst['ring_mm']:.3f} mm < {min_ring} mm (pad {worst['pad_mm']} − drill {worst['drill_mm']})/2 at ({worst['x']}, {worst['y']})", "data": worst})
        elif rec_ring and worst["ring_mm"] < rec_ring:
            problems.append({"severity": "warning", "rule": "GER-ANNULAR-RING-RECOMMENDED", "msg": f"annular ring {worst['ring_mm']:.3f} mm below recommended {rec_ring} mm", "data": worst})

    for lname in ("top", "bottom"):
        if lname in layers and layers[lname]["draws"] == 0 and layers[lname]["flashes"] == 0:
            problems.append({"severity": "warning", "rule": "GER-EMPTY-LAYER", "msg": f"{layers[lname]['file']} has no geometry"})

    result = {
        "ok": not any(p["severity"] == "error" for p in problems),
        "file": str(zp),
        "profile": profile_name,
        "files": files,
        "layers": layers,
        "outline": None if not outline else {"file": outline["file"], "extents_mm": outline["centerline_extents_mm"], "closed": open_ends == 0 and bool(contours), "contours": len(contours), "open_ends": open_ends, "apertures": len(outline["apertures"])},
        "board": board,
        "min_trace_mm": None if min_trace is None else round(min_trace, 4),
        "copper_to_edge": copper_edge,
        "annular_rings": rings,
        "drills": [{k: v for k, v in d.items() if k != "positions"} for d in drills],
        "problems": problems,
        "notes": notes + ["min_space_mm requires Gerber clearance analysis; rely on the EDA DRC report for spacing.", "Zip entry names with non-UTF8 flags are re-decoded (cp437→utf-8)."],
    }
    emit(result, a.out)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
