#!/usr/bin/env python3
"""validate_board.py -- stdlib-only validator for enclosure/board.json (schema pcb3d/board.v1).

Contract: docs/CONTRACTS.md section 5. Runs standalone with no third-party deps:

    python validate_board.py enclosure/board.json
    python validate_board.py enclosure/board.json --overlay enclosure/board-overlay.json

Output (stdout, JSON): {"ok": bool, "problems": [{"severity", "msg", "path"}, ...]}
Exit codes: 0 = no error-severity problems, 1 = at least one error (or unreadable/invalid input).
Severity model (CONTRACTS section 4): "error" fails the gate; "warning"/"info" are reported only.

Overlay (pcb3d/board-overlay.v1): hand-maintained corrections merged into the generated
board.json BEFORE validation. components/connectors are keyed by designator (fields
override), keepouts is a list keyed by "name" (same name replaces, otherwise appended).
Overlay fields that differ from the on-disk board.json values produce a "overlay not
applied" warning, so a clean run is the proof that the overlay was merged into
enclosure/board.json after the last board-json regeneration.
"""

from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "pcb3d/board.v1"
OVERLAY_SCHEMA = "pcb3d/board-overlay.v1"
EPS = 1e-6

THICKNESS_MIN = 0.4
THICKNESS_MAX = 3.2

SIDES = ("top", "bottom")
EDGES = ("left", "right", "top", "bottom")
HEIGHT_SOURCES = ("property", "3d-model", "heuristic")
KINDS = (
    "connector", "mcu", "module", "passive", "power", "crystal",
    "antenna", "button", "display", "sensor", "mechanical", "other",
)


def _num(x) -> bool:
    """True for int/float (bool excluded -- bool is an int subclass in Python)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _xy(v) -> bool:
    return isinstance(v, (list, tuple)) and len(v) == 2 and all(_num(c) for c in v)


# ---------------------------------------------------------------------------
# geometry helpers (2D, mm)
# ---------------------------------------------------------------------------

def _orient(a, b, c) -> int:
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if v > EPS:
        return 1
    if v < -EPS:
        return -1
    return 0


def _on_segment(a, b, c) -> bool:
    """c is collinear with a-b; is c within the bounding box of a-b?"""
    return (
        min(a[0], b[0]) - EPS <= c[0] <= max(a[0], b[0]) + EPS
        and min(a[1], b[1]) - EPS <= c[1] <= max(a[1], b[1]) + EPS
    )


def _segments_intersect(p1, p2, p3, p4) -> bool:
    o1, o2 = _orient(p1, p2, p3), _orient(p1, p2, p4)
    o3, o4 = _orient(p3, p4, p1), _orient(p3, p4, p2)
    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and _on_segment(p1, p2, p3):
        return True
    if o2 == 0 and _on_segment(p1, p2, p4):
        return True
    if o3 == 0 and _on_segment(p3, p4, p1):
        return True
    if o4 == 0 and _on_segment(p3, p4, p2):
        return True
    return False


def _point_in_polygon(pt, ring) -> bool:
    """Ray casting; ring is an implicitly closed list of [x, y]."""
    inside = False
    x, y = pt
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            x_cross = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x_cross > x:
                inside = not inside
    return inside


def _point_segment_distance(pt, a, b) -> float:
    px, py = pt
    dx, dy = b[0] - a[0], b[1] - a[1]
    seg_len2 = dx * dx + dy * dy
    if seg_len2 <= EPS * EPS:
        return math.hypot(px - a[0], py - a[1])
    t = ((px - a[0]) * dx + (py - a[1]) * dy) / seg_len2
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (a[0] + t * dx), py - (a[1] + t * dy))


def _polygon_area(ring) -> float:
    area = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


# ---------------------------------------------------------------------------
# overlay merge
# ---------------------------------------------------------------------------

def merge_overlay(board: dict, overlay: dict, problems: list) -> dict:
    """Return a deep-enough copy of board with overlay entries applied.

    components/connectors: keyed by designator, overlay fields override (shallow,
    per entry). connectors may add a connector for an existing component designator.
    keepouts: list keyed by "name" -- same name replaces the entry, else appended.

    When a merged field differs from the on-disk value, record a warning: the
    overlay exists on disk but board.json has not absorbed it yet (CONTRACTS
    section 5 says board.json is regenerated, so the agent must re-apply the
    overlay after every regeneration; a clean validation has zero such warnings).
    """
    merged = json.loads(json.dumps(board))  # cheap deep copy of JSON data

    def flag_not_applied(where: str, field: str, old, new) -> None:
        problems.append({
            "severity": "warning",
            "msg": "overlay not applied to board.json: %s.%s is %r in board.json but %r in overlay"
                   % (where, field, old, new),
            "path": "overlay.%s.%s" % (where, field),
        })

    schema = overlay.get("schema")
    if schema is None:
        problems.append({
            "severity": "warning",
            "msg": "overlay has no schema field (expected %s)" % OVERLAY_SCHEMA,
            "path": "overlay.schema",
        })
    elif schema != OVERLAY_SCHEMA:
        problems.append({
            "severity": "warning",
            "msg": "overlay schema %r is not %s" % (schema, OVERLAY_SCHEMA),
            "path": "overlay.schema",
        })

    comp_by_desig = {c.get("designator"): c for c in merged.get("components", []) if isinstance(c, dict)}
    conn_by_desig = {c.get("designator"): c for c in merged.get("connectors", []) if isinstance(c, dict)}

    o_components = overlay.get("components")
    if o_components is not None:
        if not isinstance(o_components, dict):
            problems.append({"severity": "error", "msg": "overlay.components must be an object keyed by designator",
                             "path": "overlay.components"})
        else:
            for desig, fields in o_components.items():
                path = "overlay.components.%s" % desig
                if not isinstance(fields, dict):
                    problems.append({"severity": "error", "msg": "overlay entry must be an object of field overrides",
                                     "path": path})
                    continue
                target = comp_by_desig.get(desig)
                if target is None:
                    problems.append({"severity": "error",
                                     "msg": "overlay component %r does not exist in board.json components" % desig,
                                     "path": path})
                    continue
                for field, value in fields.items():
                    old = target.get(field)
                    if field in target and old != value:
                        flag_not_applied("components.%s" % desig, field, old, value)
                    target[field] = value

    o_connectors = overlay.get("connectors")
    if o_connectors is not None:
        if not isinstance(o_connectors, dict):
            problems.append({"severity": "error", "msg": "overlay.connectors must be an object keyed by designator",
                             "path": "overlay.connectors"})
        else:
            for desig, fields in o_connectors.items():
                path = "overlay.connectors.%s" % desig
                if not isinstance(fields, dict):
                    problems.append({"severity": "error", "msg": "overlay entry must be an object of field overrides",
                                     "path": path})
                    continue
                if desig not in comp_by_desig:
                    problems.append({"severity": "error",
                                     "msg": "overlay connector %r does not reference an existing component designator" % desig,
                                     "path": path})
                    continue
                target = conn_by_desig.get(desig)
                if target is None:
                    target = {"designator": desig}
                    merged.setdefault("connectors", []).append(target)
                    conn_by_desig[desig] = target
                for field, value in fields.items():
                    old = target.get(field)
                    if field in target and old != value:
                        flag_not_applied("connectors.%s" % desig, field, old, value)
                    target[field] = value

    o_keepouts = overlay.get("keepouts")
    if o_keepouts is not None:
        if not isinstance(o_keepouts, list):
            problems.append({"severity": "error", "msg": "overlay.keepouts must be a list", "path": "overlay.keepouts"})
        else:
            keepouts = merged.setdefault("keepouts", [])
            by_name = {k.get("name"): k for k in keepouts if isinstance(k, dict)}
            for entry in o_keepouts:
                if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                    problems.append({"severity": "error",
                                     "msg": "each overlay keepout needs a string name", "path": "overlay.keepouts"})
                    continue
                existing = by_name.get(entry["name"])
                if existing is None:
                    keepouts.append(json.loads(json.dumps(entry)))
                    by_name[entry["name"]] = keepouts[-1]
                else:
                    for field, value in entry.items():
                        old = existing.get(field)
                        if field in existing and old != value:
                            flag_not_applied("keepouts.%s" % entry["name"], field, old, value)
                        existing[field] = value

    unknown = set(overlay) - {"schema", "components", "connectors", "keepouts"}
    for key in sorted(unknown):
        problems.append({"severity": "warning", "msg": "unknown overlay section %r ignored" % key,
                         "path": "overlay.%s" % key})

    return merged


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------

def validate(board: dict, overlay: dict | None = None) -> list:
    """Validate a board dict (optionally with an overlay merged in first).

    Returns a list of {"severity", "msg", "path"} problems; error severity means
    the gate fails. Never raises on bad input data -- everything becomes problems.
    """
    problems: list = []

    if overlay is not None:
        if not isinstance(overlay, dict):
            problems.append({"severity": "error", "msg": "overlay must be a JSON object", "path": "overlay"})
            overlay = None
        else:
            board = merge_overlay(board, overlay, problems)

    def add(severity: str, msg: str, path: str) -> None:
        problems.append({"severity": severity, "msg": msg, "path": path})

    if not isinstance(board, dict):
        add("error", "board.json must be a JSON object", "")
        return problems

    # --- schema / units -----------------------------------------------------
    if board.get("schema") != SCHEMA:
        add("error", "schema must be %r, got %r" % (SCHEMA, board.get("schema")), "schema")
    if board.get("units") != "mm":
        add("error", "units must be 'mm', got %r" % board.get("units"), "units")

    # --- source -------------------------------------------------------------
    source = board.get("source")
    if not isinstance(source, dict):
        add("warning", "no source block; record eda/project/board for traceability", "source")
    elif not source.get("step"):
        add("warning", "source.step is empty; check_fit.py needs the exported PCB STEP", "source.step")

    # --- outline ------------------------------------------------------------
    outline = board.get("outline")
    if not isinstance(outline, dict):
        add("error", "outline object is missing", "outline")
        outline = {}
    points = outline.get("points")
    if not isinstance(points, list) or len(points) < 3:
        add("error", "outline.points must be a list of at least 3 [x, y] points", "outline.points")
        points = []
    else:
        bad = [i for i, p in enumerate(points) if not _xy(p)]
        if bad:
            add("error", "%d outline point(s) are not [x, y] number pairs (first bad index %d)"
                % (len(bad), bad[0]), "outline.points[%d]" % bad[0])
            points = [p for p in points if _xy(p)]

    ring: list = []
    if len(points) >= 3:
        ring = [[float(p[0]), float(p[1])] for p in points]
        closed_flag = outline.get("closed")
        first, last = ring[0], ring[-1]
        explicitly_closed = abs(first[0] - last[0]) <= EPS and abs(first[1] - last[1]) <= EPS
        if explicitly_closed:
            if len(ring) > 3:
                ring.pop()  # drop the repeated point; segments close implicitly
            if closed_flag is False:
                add("error", "outline.closed is false but points repeat the first point (ring is closed)",
                    "outline.closed")
        else:
            # Auto-close: the contract's normal form is closed=true with a
            # non-repeated first point (see CONTRACTS section 5 example).
            if closed_flag is True:
                pass  # contract-normal shape, nothing to report
            elif closed_flag is False:
                add("error", "outline.closed is false; board outline must be a closed polyline", "outline.closed")
            else:
                add("warning", "outline.closed not set; geometry auto-closed for validation", "outline.closed")

        # consecutive duplicate points
        dup = [i for i in range(len(ring) - 1)
               if abs(ring[i][0] - ring[i + 1][0]) <= EPS and abs(ring[i][1] - ring[i + 1][1]) <= EPS]
        if dup:
            add("warning", "duplicate consecutive outline points at index %d" % dup[0],
                "outline.points[%d]" % dup[0])

        if _polygon_area(ring) <= EPS * EPS:
            add("error", "outline has zero area (degenerate polygon)", "outline.points")

        # simple non-self-intersection test: O(n^2), adjacent segments skipped
        n = len(ring)
        intersections = 0
        for i in range(n):
            a1, a2 = ring[i], ring[(i + 1) % n]
            if abs(a1[0] - a2[0]) <= EPS and abs(a1[1] - a2[1]) <= EPS:
                continue
            for j in range(i + 1, n):
                if j == i or (j + 1) % n == i or (i + 1) % n == j:
                    continue  # adjacent segments share a vertex by construction
                b1, b2 = ring[j], ring[(j + 1) % n]
                if abs(b1[0] - b2[0]) <= EPS and abs(b1[1] - b2[1]) <= EPS:
                    continue
                if _segments_intersect(a1, a2, b1, b2):
                    intersections += 1
                    if intersections <= 3:
                        add("error", "outline self-intersects: segments %d-%d and %d-%d cross near (%.3f, %.3f)"
                            % (i, (i + 1) % n, j, (j + 1) % n, b1[0], b1[1]), "outline.points")
        if intersections > 3:
            add("error", "outline has %d self-intersections in total (first 3 reported)" % intersections,
                "outline.points")

    # --- thickness ----------------------------------------------------------
    thickness = board.get("thickness")
    if not _num(thickness):
        add("error", "thickness must be a number in mm", "thickness")
    elif not (THICKNESS_MIN <= thickness <= THICKNESS_MAX):
        add("error", "thickness %.3f mm outside the supported range %.1f-%.1f mm"
            % (thickness, THICKNESS_MIN, THICKNESS_MAX), "thickness")

    # --- mounting holes -----------------------------------------------------
    holes = board.get("mounting_holes")
    if holes is None:
        add("warning", "no mounting_holes recorded; an enclosure usually screws or snaps to something", "mounting_holes")
    elif not isinstance(holes, list):
        add("error", "mounting_holes must be a list", "mounting_holes")
        holes = []
    seen_holes: set = set()
    for i, hole in enumerate(holes):
        path = "mounting_holes[%d]" % i
        if not isinstance(hole, dict):
            add("error", "mounting hole must be an object", path)
            continue
        desig = hole.get("designator")
        if not isinstance(desig, str) or not desig:
            add("error", "mounting hole needs a string designator", path + ".designator")
            desig = None
        elif desig in seen_holes:
            add("warning", "duplicate mounting hole designator %r" % desig, path + ".designator")
        if desig:
            seen_holes.add(desig)
        x, y = hole.get("x"), hole.get("y")
        if not _num(x) or not _num(y):
            add("error", "hole center x/y must be numbers", path + ".x")
        else:
            if not _num(hole.get("d")) or hole.get("d") <= 0:
                add("error", "hole diameter d must be a positive number", path + ".d")
            if ring and len(ring) >= 3:
                if not _point_in_polygon((x, y), ring):
                    add("error", "mounting hole %s center (%.3f, %.3f) lies outside the board outline"
                        % (desig or "?", x, y), path + ".x")
                elif _num(hole.get("d")) and hole.get("d") > 0:
                    radius = hole["d"] / 2.0
                    for k in range(len(ring)):
                        if _point_segment_distance((x, y), ring[k], ring[(k + 1) % len(ring)]) < radius:
                            add("warning", "hole %s circle (d=%.2f) crosses the outline edge %d-%d"
                                % (desig or "?", hole["d"], k, (k + 1) % len(ring)), path + ".d")
                            break
        if "plated" not in hole:
            add("warning", "hole %s has no plated flag (true =PTH, false=NPTH)" % (desig or "?"), path + ".plated")
        elif not isinstance(hole["plated"], bool):
            add("error", "hole %s plated must be a boolean" % (desig or "?"), path + ".plated")

    # --- components ---------------------------------------------------------
    components = board.get("components")
    if components is None:
        add("warning", "no components recorded; fit/clearance checks will be blind", "components")
    elif not isinstance(components, list):
        add("error", "components must be a list", "components")
        components = []
    seen_comps: set = set()
    for i, comp in enumerate(components):
        path = "components[%d]" % i
        if not isinstance(comp, dict):
            add("error", "component must be an object", path)
            continue
        desig = comp.get("designator")
        if not isinstance(desig, str) or not desig:
            add("error", "component needs a string designator", path + ".designator")
            desig = None
        elif desig in seen_comps:
            add("error", "duplicate component designator %r" % desig, path + ".designator")
        if desig:
            seen_comps.add(desig)
        if not _xy(comp.get("center")):
            add("error", "component %s center must be [x, y] in mm" % (desig or "?"), path + ".center")
        kind = comp.get("kind")
        if kind is None:
            add("warning", "component %s has no kind" % (desig or "?"), path + ".kind")
        elif kind not in KINDS:
            add("warning", "component %s kind %r outside the contract enum" % (desig or "?", kind), path + ".kind")
        side = comp.get("side")
        if side not in SIDES:
            add("error", "component %s side must be 'top' or 'bottom', got %r" % (desig or "?", side), path + ".side")
        bbox = comp.get("bbox")
        if not isinstance(bbox, dict) or not _xy(bbox.get("min")) or not _xy(bbox.get("max")):
            add("error", "component %s bbox needs min:[x, y] and max:[x, y]" % (desig or "?"), path + ".bbox")
        else:
            mn, mx = bbox["min"], bbox["max"]
            for axis, name in ((0, "x"), (1, "y")):
                if not mn[axis] < mx[axis]:
                    add("error", "component %s bbox min.%s (%.3f) must be < max.%s (%.3f)"
                        % (desig or "?", name, mn[axis], name, mx[axis]), path + ".bbox")
        height = comp.get("height")
        if not _num(height) or height <= 0:
            add("warning", "component %s height must be a positive mm number; without it clearance_top cannot be trusted"
                % (desig or "?"), path + ".height")
        hsrc = comp.get("height_source")
        if hsrc is None:
            add("warning", "component %s has no height_source (property|3d-model|heuristic)" % (desig or "?"),
                path + ".height_source")
        elif hsrc not in HEIGHT_SOURCES:
            add("warning", "component %s height_source %r outside the contract enum (property|3d-model|heuristic)"
                % (desig or "?", hsrc), path + ".height_source")
        rot = comp.get("rotation")
        if rot is not None and not _num(rot):
            add("error", "component %s rotation must be a number (degrees)" % (desig or "?"), path + ".rotation")

    # --- connectors ---------------------------------------------------------
    connectors = board.get("connectors")
    if connectors is None:
        add("warning", "no connectors recorded; no wall cutouts can be derived", "connectors")
    elif not isinstance(connectors, list):
        add("error", "connectors must be a list", "connectors")
        connectors = []
    for i, conn in enumerate(connectors):
        path = "connectors[%d]" % i
        if not isinstance(conn, dict):
            add("error", "connector must be an object", path)
            continue
        desig = conn.get("designator")
        if not isinstance(desig, str) or not desig:
            add("error", "connector needs a string designator", path + ".designator")
        elif desig not in seen_comps:
            add("error", "connector %s references a designator that is not in components" % desig,
                path + ".designator")
        elif components and isinstance(components, list):
            comp = next((c for c in components if isinstance(c, dict) and c.get("designator") == desig), None)
            if comp is not None and comp.get("kind") not in (None, "connector"):
                add("warning", "connector %s points at a component of kind %r (expected 'connector')"
                    % (desig, comp.get("kind")), path + ".designator")
        edge = conn.get("edge")
        if edge not in EDGES:
            add("error", "connector %s edge %r must be one of %s" % (desig or "?", edge, "|".join(EDGES)),
                path + ".edge")
        if not _xy(conn.get("center")):
            add("error", "connector %s center must be [x, y] in mm" % (desig or "?"), path + ".center")
        size = conn.get("size")
        if _num(size):
            if size <= 0:
                add("error", "connector %s size must be positive" % (desig or "?"), path + ".size")
        elif _xy(size):
            if not (size[0] > 0 and size[1] > 0):
                add("error", "connector %s size [w, h] entries must be positive" % (desig or "?"), path + ".size")
        else:
            add("error", "connector %s size must be a number or [w, h] in mm" % (desig or "?"), path + ".size")
        depth = conn.get("depth")
        if depth is None:
            add("warning", "connector %s has no depth; cutout pockets will fall back to wall thickness"
                % (desig or "?"), path + ".depth")
        elif not _num(depth) or depth <= 0:
            add("error", "connector %s depth must be a positive mm number" % (desig or "?"), path + ".depth")
        ctype = conn.get("type")
        if not isinstance(ctype, str) or not ctype:
            add("warning", "connector %s has no type string (e.g. 'usb-c')" % (desig or "?"), path + ".type")

    # --- keepouts -----------------------------------------------------------
    keepouts = board.get("keepouts")
    if keepouts is not None:
        if not isinstance(keepouts, list):
            add("error", "keepouts must be a list", "keepouts")
            keepouts = []
        seen_names: set = set()
        for i, keep in enumerate(keepouts):
            path = "keepouts[%d]" % i
            if not isinstance(keep, dict):
                add("error", "keepout must be an object", path)
                continue
            name = keep.get("name")
            if not isinstance(name, str) or not name:
                add("error", "keepout needs a string name", path + ".name")
            elif name in seen_names:
                add("warning", "duplicate keepout name %r" % name, path + ".name")
            if name:
                seen_names.add(name)
            bbox = keep.get("bbox")
            if not isinstance(bbox, dict) or not _xy(bbox.get("min")) or not _xy(bbox.get("max")):
                add("error", "keepout %s bbox needs min:[x, y] and max:[x, y]" % (name or "?"), path + ".bbox")
            else:
                mn, mx = bbox["min"], bbox["max"]
                for axis, axis_name in ((0, "x"), (1, "y")):
                    if not mn[axis] < mx[axis]:
                        add("error", "keepout %s bbox min.%s (%.3f) must be < max.%s (%.3f)"
                            % (name or "?", axis_name, mn[axis], axis_name, mx[axis]), path + ".bbox")

    return problems


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _load_json_file(path: str, problems: list):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        problems.append({"severity": "error", "msg": "file not found: %s" % path, "path": path})
    except json.JSONDecodeError as exc:
        problems.append({"severity": "error", "msg": "invalid JSON in %s: %s" % (path, exc), "path": path})
    except OSError as exc:
        problems.append({"severity": "error", "msg": "cannot read %s: %s" % (path, exc), "path": path})
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate enclosure/board.json (schema pcb3d/board.v1); stdlib-only.")
    parser.add_argument("board", help="path to enclosure/board.json")
    parser.add_argument("--overlay", default=None,
                        help="path to enclosure/board-overlay.json; entries are merged before validation")
    args = parser.parse_args(argv)

    problems: list = []
    board = _load_json_file(args.board, problems)
    overlay = None
    if args.overlay and board is not None:
        overlay = _load_json_file(args.overlay, problems)

    if board is not None:
        problems.extend(validate(board, overlay))

    ok = not any(p.get("severity") == "error" for p in problems)
    print(json.dumps({"ok": ok, "problems": problems}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
