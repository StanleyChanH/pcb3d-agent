"""pcb3d_enclosure — parametric, printable enclosures driven by ``board.json``.

Public API (what custom scripts use)::

    from pcb3d_enclosure import Board, Design, Part, build_box_lid, build_clamshell, build_open_frame

    board = Board.load("enclosure/board.json")
    design = Design.load("enclosure/design.yaml")
    parts = build_box_lid(board, design)      # -> list[Part]
    for p in parts:
        p.export("enclosure/build")           # writes <name>.step and <name>.stl

A custom script passed to ``build.py --python`` must define ``build(board, design) -> list[Part]``.
Units are millimetres. The model origin is the board outline's bounding-box minimum at z = 0
(z = 0 is the top of the body's floor, i.e. the base of the board standoffs).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

try:  # build123d is only importable inside the kit's uv environment
    from build123d import (
        Align,
        Axis,
        Box,
        Cylinder,
        Face,
        Location,
        Plane,
        Polyline,
        Pos,
        Rectangle,
        RectangleRounded,
        Wire,
        export_step,
        export_stl,
        extrude,
        import_step,
        offset,
    )
except ImportError as _e:  # pragma: no cover
    raise ImportError(
        "pcb3d_enclosure needs build123d; run tools through `uv run --project .pcb3d/kit python …`"
    ) from _e

STYLES = ("box_lid", "clamshell", "open_frame")
NOTES: list[str] = []  # builder-time warnings (cleared per build)

__all__ = [
    "Board",
    "Design",
    "Part",
    "build_box_lid",
    "build_clamshell",
    "build_open_frame",
    "box",
    "cylinder",
    "rounded_rect_face",
    "polygon_face",
    "extrude_text",
    "STYLES",
]


# --------------------------------------------------------------------------- data
@dataclass
class Bbox:
    min: tuple[float, float]
    max: tuple[float, float]

    @property
    def size(self) -> tuple[float, float]:
        return (self.max[0] - self.min[0], self.max[1] - self.min[1])

    @property
    def center(self) -> tuple[float, float]:
        return ((self.min[0] + self.max[0]) / 2, (self.min[1] + self.max[1]) / 2)


@dataclass
class Component:
    designator: str
    kind: str
    side: str
    center: tuple[float, float]
    bbox: Bbox
    height: float | None
    height_source: str
    footprint: str | None = None
    lcsc: str | None = None


@dataclass
class Connector:
    designator: str
    type: str
    edge: str
    center: tuple[float, float]
    size: tuple[float, float]
    depth: float | None
    distance_to_edge: float = 0.0


@dataclass
class MountingHole:
    designator: str
    x: float
    y: float
    d: float
    plated: bool


@dataclass
class Board:
    outline: list[tuple[float, float]]
    cutouts: list[list[tuple[float, float]]]
    thickness: float
    holes: list[MountingHole]
    components: list[Component]
    connectors: list[Connector]
    keepouts: list[dict]
    source: dict
    offset_xy: tuple[float, float] = (0.0, 0.0)

    @classmethod
    def load(cls, path: str | Path) -> "Board":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("schema") != "pcb3d/board.v1":
            raise ValueError(f"unsupported board schema: {data.get('schema')!r} (expected pcb3d/board.v1)")
        if data.get("units", "mm") != "mm":
            raise ValueError("board.json units must be mm")
        pts = [(float(x), float(y)) for x, y in data["outline"]["points"]]
        if len(pts) > 1 and pts[0] == pts[-1]:
            pts = pts[:-1]
        minx = min(p[0] for p in pts)
        miny = min(p[1] for p in pts)
        ox, oy = (minx, miny) if data.get("origin", "outline-min") == "outline-min" else (0.0, 0.0)

        def loc(p: Iterable[float]) -> tuple[float, float]:
            x, y = float(p[0]), float(p[1])
            return (x - ox, y - oy)

        comps = []
        for c in data.get("components", []):
            b = c["bbox"]
            comps.append(
                Component(
                    designator=c["designator"],
                    kind=c.get("kind", "other"),
                    side=c.get("side", "top"),
                    center=loc(c["center"]),
                    bbox=Bbox(loc(b["min"]), loc(b["max"])),
                    height=c.get("height"),
                    height_source=c.get("height_source", "unknown"),
                    footprint=c.get("footprint"),
                    lcsc=c.get("lcsc"),
                )
            )
        conns = []
        for k in data.get("connectors", []):
            conns.append(
                Connector(
                    designator=k["designator"],
                    type=k.get("type", "port"),
                    edge=k.get("edge", "bottom"),
                    center=loc(k["center"]),
                    size=(float(k["size"][0]), float(k["size"][1])),
                    depth=k.get("depth"),
                    distance_to_edge=float(k.get("distanceToEdgeMm", 0.0)),
                )
            )
        holes = [
            MountingHole(h.get("designator") or f"H{i + 1}", *loc([h["x"], h["y"]]), float(h["d"]), bool(h.get("plated")))
            for i, h in enumerate(data.get("mounting_holes", []))
        ]
        cutouts = [[loc(p) for p in loop] for loop in data.get("outline", {}).get("cutouts", [])]
        keepouts = []
        for k in data.get("keepouts", []):
            kk = dict(k)
            if "bbox" in kk:
                kk["bbox"] = {"min": loc(kk["bbox"]["min"]), "max": loc(kk["bbox"]["max"])}
            keepouts.append(kk)
        return cls(
            outline=[loc(p) for p in pts],
            cutouts=cutouts,
            thickness=float(data.get("thickness", 1.6)),
            holes=holes,
            components=comps,
            connectors=conns,
            keepouts=keepouts,
            source=data.get("source", {}),
            offset_xy=(ox, oy),
        )

    @property
    def bbox(self) -> Bbox:
        xs = [p[0] for p in self.outline]
        ys = [p[1] for p in self.outline]
        return Bbox((min(xs), min(ys)), (max(xs), max(ys)))

    def top_components(self) -> list[Component]:
        return [c for c in self.components if c.side == "top"]

    def bottom_components(self) -> list[Component]:
        return [c for c in self.components if c.side == "bottom"]

    def max_top_height(self, default: float = 3.0) -> float:
        hs = [c.height for c in self.top_components() if c.height]
        return max(hs) if hs else default

    def max_bottom_height(self, default: float = 0.0) -> float:
        hs = [c.height for c in self.bottom_components() if c.height]
        return max(hs) if hs else default


@dataclass
class Design:
    style: str = "box_lid"
    wall: float = 2.0
    floor: float = 1.6
    lid: float = 1.6
    clearance: float = 0.5
    clearance_top: float = 2.0
    board_standoff: float = 3.0
    mounting: dict = field(default_factory=lambda: {"type": "self_tap_m3"})
    lid_joint: dict = field(default_factory=lambda: {"type": "lip", "lip_height": 2.0, "lip_clearance": 0.25})
    cutouts: str = "auto"
    manual_cutouts: list[dict] = field(default_factory=list)
    feet: dict = field(default_factory=lambda: {"enabled": True, "height": 1.0, "diameter": 8.0})
    text: dict | None = None
    fillet: float = 0.0
    raw: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path | None) -> "Design":
        if path is None:
            return cls()
        import yaml  # PyYAML is part of the kit environment

        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict) -> "Design":
        known = {k: raw[k] for k in ("style", "wall", "floor", "lid", "clearance", "clearance_top", "board_standoff", "cutouts", "fillet") if k in raw}
        d = cls(
            **known,
            mounting=dict(raw.get("mounting") or {"type": "self_tap_m3"}),
            lid_joint=dict(raw.get("lid_joint") or {"type": "lip", "lip_height": 2.0, "lip_clearance": 0.25}),
            manual_cutouts=list(raw.get("manual_cutouts") or []),
            feet=dict(raw.get("feet") or {"enabled": False}),
            text=raw.get("text"),
            raw=dict(raw),
        )
        if d.style not in STYLES:
            raise ValueError(f"unknown style {d.style!r}; expected one of {STYLES}")
        return d


# --------------------------------------------------------------------------- parts
@dataclass
class Part:
    name: str
    solid: Any
    role: str = "part"  # body | lid | frame | other
    holes: list[dict] = field(default_factory=list)  # mounting/lid holes: {x,y,d,z0,z1,kind}
    notes: list[str] = field(default_factory=list)

    def bbox(self) -> tuple[float, float, float, float, float, float]:
        bb = self.solid.bounding_box()
        return (bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z)

    def volume(self) -> float:
        return float(self.solid.volume)

    def export(self, out_dir: str | Path, formats: tuple[str, ...] = ("step", "stl")) -> dict[str, Path]:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        written: dict[str, Path] = {}
        if "step" in formats:
            p = out / f"{self.name}.step"
            export_step(self.solid, str(p))
            written["step"] = p
        if "stl" in formats:
            p = out / f"{self.name}.stl"
            export_stl(self.solid, str(p), tolerance=0.05, angular_tolerance=0.2)
            written["stl"] = p
        if "3mf" in formats:
            try:
                from build123d import export_3mf

                p = out / f"{self.name}.3mf"
                export_3mf(self.solid, str(p))
                written["3mf"] = p
            except Exception as e:  # pragma: no cover - 3MF support depends on the build123d build
                self.notes.append(f"3mf export skipped: {e}")
        return written


# --------------------------------------------------------------------------- geometry helpers
def polygon_face(points: list[tuple[float, float]], z: float = 0.0) -> Face:
    """Face from a closed 2D polygon (mm) on plane z, wound so the normal points +Z (extrude goes up)."""
    pts = list(points)
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    face = Face(Wire(Polyline(*[(x, y, z) for x, y in pts], close=True)))
    try:
        if face.normal_at().Z < 0:
            face = Face(Wire(Polyline(*[(x, y, z) for x, y in reversed(pts)], close=True)))
    except Exception:  # pragma: no cover
        pass
    return face


def rounded_rect_face(w: float, h: float, r: float, center: tuple[float, float] = (0, 0), z: float = 0.0) -> Face:
    r = max(0.0, min(r, min(w, h) / 2 - 1e-3))
    if r <= 0:
        return Pos(center[0], center[1], z) * Rectangle(w, h)
    return Pos(center[0], center[1], z) * RectangleRounded(w, h, r)


def box(w: float, h: float, d: float, center: tuple[float, float, float] | None = None) -> Any:
    b = Box(w, h, d, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(*center) * b if center else b


def cylinder(d: float, h: float, center: tuple[float, float, float] | None = None) -> Any:
    """Vertical cylinder of diameter d and height h, base at center z (default z=0)."""
    c = Cylinder(d / 2, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(*center) * c if center else c


def extrude_text(text: str, size: float, depth: float, center: tuple[float, float, float], font: str = "Arial") -> Any | None:
    """Embossed text solid (mm). Returns None when no font backend is available."""
    try:
        from build123d import Text

        t = Text(text, size, font=font, align=(Align.CENTER, Align.CENTER))
        sol = extrude(t, amount=depth)
        return Pos(center[0], center[1], center[2]) * sol
    except Exception:
        return None


def _offset_face(face: Face, amount: float) -> Any:
    """Outward (positive) / inward (negative) 2D offset of a planar face.

    build123d's `offset()` returns a Sketch (it may contain several faces) and accepts the default
    `kind` only on recent builds — passing kind="arc" raises KeyError on 0.15, so we never pass it.
    Fallback: a bounding-box rectangle of the target size (shape detail is lost; recorded in NOTES).
    """
    if abs(amount) < 1e-6:
        return face
    try:
        return offset(face, amount)
    except Exception:
        bb = face.bounding_box()
        NOTES.append(f"offset({amount}) fell back to a bounding-box rectangle")
        return Rectangle(bb.size.X + 2 * amount, bb.size.Y + 2 * amount).moved(Location((bb.center.X, bb.center.Y, 0)))


def _cutout_solid(center: tuple[float, float], size: tuple[float, float], z0: float, z1: float, radius: float = 0.4) -> Any:
    """Vertical rounded slot (through a wall) from z0 to z1 at xy center."""
    face = rounded_rect_face(size[0], size[1], radius, center, z0)
    return extrude(face, amount=z1 - z0)


# --------------------------------------------------------------------------- builders
def _board_face(board: Board, offset_amount: float) -> Face:
    return _offset_face(polygon_face(board.outline), offset_amount)


def _lid_holes_for(design: Design, board: Board) -> list[dict]:
    """Positions of lid screws (corner bosses outside the board) when lid_joint.type == lip_screw_m3."""
    bb = board.bbox
    r = 3.5  # boss radius (7 mm OD) for M3
    inset = r + 0.6
    return [
        {"x": bb.min[0] - design.clearance - r - 0.6, "y": bb.min[1] - design.clearance - r - 0.6, "kind": "lid", "d": r * 2},
        {"x": bb.max[0] + design.clearance + r + 0.6, "y": bb.min[1] - design.clearance - r - 0.6, "kind": "lid", "d": r * 2},
        {"x": bb.min[0] - design.clearance - r - 0.6, "y": bb.max[1] + design.clearance + r + 0.6, "kind": "lid", "d": r * 2},
        {"x": bb.max[0] + design.clearance + r + 0.6, "y": bb.max[1] + design.clearance + r + 0.6, "kind": "lid", "d": r * 2},
    ]


def _mount_params(design: Design) -> dict:
    t = str(design.mounting.get("type", "self_tap_m3")).lower()
    if t == "heat_set_m3":
        return {"type": t, "boss_d": 8.0, "pilot_d": 4.2, "screw_clearance": 3.4, "pilot_depth": 4.5}
    if t in ("self_tap_m3", "snap_in"):
        return {"type": t, "boss_d": 6.5, "pilot_d": 2.9, "screw_clearance": 3.4, "pilot_depth": 8.0}
    return {"type": "none", "boss_d": 6.5, "pilot_d": 0.0, "screw_clearance": 3.4, "pilot_depth": 0.0}


def build_box_lid(board: Board, design: Design) -> list[Part]:
    """Body with floor, walls, board standoffs on the mounting holes, connector cutouts; lid with lip."""
    NOTES.clear()
    notes: list[str] = list(NOTES)
    mp = _mount_params(design)
    standoff = max(design.board_standoff, board.max_bottom_height() + 0.5 if board.bottom_components() else design.board_standoff)
    if standoff != design.board_standoff:
        notes.append(f"board_standoff raised to {standoff:.2f} mm to clear bottom-side components")
    board_top = design.floor + standoff + board.thickness
    lip = design.lid_joint
    lip_h = float(lip.get("lip_height", 2.0))
    lip_clr = float(lip.get("lip_clearance", 0.25))
    joint = str(lip.get("type", "lip")).lower()
    # The lid lip hangs into the cavity by lip_h; without extra wall it would eat the top clearance
    # of the tallest (edge) component — found by check_fit against the real PCB STEP on the blink board.
    inner_h = standoff + board.thickness + board.max_top_height() + design.clearance_top + (lip_h if joint != "none" else 0.0)
    body_h = design.floor + inner_h

    outline = _board_face(board, 0.0)
    cavity = _offset_face(outline, design.clearance)
    outer_extra = design.clearance + design.wall
    if joint == "lip_screw_m3":
        outer_extra += 8.6  # room for the corner lid bosses outside the board
    outer = _offset_face(outline, outer_extra)

    # --- body
    body = extrude(outer, amount=body_h)
    cavity_solid = Pos(0, 0, design.floor) * extrude(cavity, amount=inner_h + 1.0)
    body = body - cavity_solid
    # soften outer vertical edges
    if design.fillet > 0:
        try:
            body = body.edges().filter_by(Axis.Z).fillet(design.fillet)
        except Exception as e:  # pragma: no cover
            notes.append(f"fillet skipped: {e}")

    holes: list[dict] = []
    # board standoffs on the mounting holes
    for h in board.holes:
        boss = cylinder(mp["boss_d"], standoff, (h.x, h.y, design.floor))
        body = body + boss
        if mp["type"] == "heat_set_m3":
            # insert from the floor underside: pilot through floor + into the boss, skin left at the top pierced by a tip hole
            depth = min(mp["pilot_depth"], design.floor + standoff - 0.6)
            pilot = cylinder(mp["pilot_d"], depth, (h.x, h.y, 0.0))
            tip = cylinder(2.6, design.floor + standoff - depth + 0.01, (h.x, h.y, depth))
            body = body - pilot - tip
        elif mp["type"] != "none":
            pilot = cylinder(mp["pilot_d"], design.floor + standoff + 0.01, (h.x, h.y, 0.0))
            body = body - pilot
        holes.append({"x": h.x, "y": h.y, "d": h.d, "z0": 0.0, "z1": design.floor + standoff, "kind": "board", "boss_d": mp["boss_d"]})

    # corner lid bosses
    lid_holes = []
    if joint == "lip_screw_m3":
        lid_holes = _lid_holes_for(design, board)
        for lh in lid_holes:
            boss = cylinder(lh["d"], body_h, (lh["x"], lh["y"], 0.0))
            body = body + boss
            # pilot from the top down (heat-set style pilot works for both; self-tap users can scale in design.yaml)
            pilot_d = float(lip.get("pilot_d", 4.2))
            pilot_depth = float(lip.get("pilot_depth", 4.5))
            pilot = Pos(lh["x"], lh["y"], body_h - pilot_depth) * Cylinder(pilot_d / 2, pilot_depth)
            body = body - pilot
            holes.append({"x": lh["x"], "y": lh["y"], "d": pilot_d, "z0": body_h - pilot_depth, "z1": body_h, "kind": "lid", "boss_d": lh["d"]})

    # connector cutouts (auto) + manual cutouts
    cutouts: list[dict] = []
    if design.cutouts == "auto":
        for c in board.connectors:
            w = max(c.size[0] if c.edge in ("top", "bottom") else c.size[1], 1.0) + 0.6
            hgt = max((c.depth or 3.0), 2.5) + 0.6
            cutouts.append({"part": "body", "face": c.edge, "center": list(c.center), "size": [w, hgt], "from": "auto", "designator": c.designator})
    cutouts += [dict(m) for m in design.manual_cutouts]
    bb = board.bbox
    wall_span = outer_extra + 2.0  # cut through wall + clearance + margin
    for co in cutouts:
        if co.get("part", "body") != "body":
            continue
        face = co.get("face", "bottom")
        shape = co.get("shape", "rect")
        cx, cy = co["center"]
        size = co.get("size", [3.0, 3.0])
        if face in ("bottom", "top"):
            y = (bb.min[1] - wall_span / 2) if face == "bottom" else (bb.max[1] + wall_span / 2)
            zc = board_top + size[1] / 2 - 0.3
            if shape == "circle":
                d = size[0]
                sol = _cutout_solid((cx, y), (d, d), zc - d / 2, zc + d / 2, d / 2)
            else:
                sol = _cutout_solid((cx, y), (size[0], wall_span), zc - size[1] / 2, zc + size[1] / 2)
        else:
            x = (bb.min[0] - wall_span / 2) if face == "left" else (bb.max[0] + wall_span / 2)
            zc = board_top + size[1] / 2 - 0.3
            if shape == "circle":
                d = size[0]
                sol = _cutout_solid((x, cy), (d, d), zc - d / 2, zc + d / 2, d / 2)
            else:
                sol = _cutout_solid((x, cy), (wall_span, size[0]), zc - size[1] / 2, zc + size[1] / 2)
        body = body - sol
        notes.append(f"cutout {co.get('designator') or co.get('from', 'manual')} on {face}: {size}")

    # feet
    if design.feet.get("enabled"):
        fd = float(design.feet.get("diameter", 8.0))
        fh = float(design.feet.get("height", 1.0))
        obb = outer.bounding_box()
        for sx in (obb.min.X + fd / 2 + 0.5, obb.max.X - fd / 2 - 0.5):
            for sy in (obb.min.Y + fd / 2 + 0.5, obb.max.Y - fd / 2 - 0.5):
                body = body + cylinder(fd, fh, (sx, sy, -fh))

    # --- lid
    lid_notes: list[str] = []
    lid_solid = extrude(outer, amount=design.lid)
    lip_ring = Pos(0, 0, -lip_h) * extrude(_offset_face(outline, design.clearance - lip_clr) - _offset_face(outline, design.clearance - lip_clr - 1.6), amount=lip_h + 0.01)
    lid_solid = lid_solid + lip_ring
    if joint == "lip_screw_m3":
        for lh in lid_holes:
            clr = cylinder(3.4, design.lid + 1.0, (lh["x"], lh["y"], -0.5))
            cbore = cylinder(6.5, design.lid - 1.2 + 0.01, (lh["x"], lh["y"], 1.2))  # counterbore from the top
            lid_solid = lid_solid - clr - cbore
    if design.text and design.text.get("content"):
        # engrave into the lid's TOP face (z = design.lid in lid-local coordinates); the cut starts just
        # above the surface so the engraved floor is exactly `depth` below it
        t_size = float(design.text.get("size", 4.0))
        t_depth = min(float(design.text.get("depth", 0.6)), design.lid - 0.4)
        t = extrude_text(str(design.text["content"]), t_size, t_depth + 0.02, (bb.center[0], bb.center[1] + bb.size[1] / 4, design.lid - t_depth - 0.01))
        if t is not None:
            lid_solid = lid_solid - t
            lid_notes.append(f"text engraved on lid top: \"{design.text['content']}\" {t_size} mm, {t_depth} mm deep")
        else:
            lid_notes.append("text engraving skipped: no font backend")
    # lid: plate sits on the body wall (bottom at body_h); the lip hangs down inside the cavity
    lid_solid = Pos(0, 0, body_h) * lid_solid
    notes.extend(NOTES)
    return [
        Part("body", body, role="body", holes=holes, notes=notes),
        Part("lid", lid_solid, role="lid", holes=[h for h in holes if h["kind"] == "lid"], notes=lid_notes),
    ]


def build_clamshell(board: Board, design: Design) -> list[Part]:
    """Two trays split horizontally above the board: lower = floor + walls, upper = deep lid with lip."""
    d2 = Design(**{**design.__dict__, "lid_joint": {"type": design.lid_joint.get("type", "lip"), "lip_height": 3.0, "lip_clearance": design.lid_joint.get("lip_clearance", 0.25)}})
    d2.lid = max(design.lid, design.wall)
    parts = build_box_lid(board, d2)
    body, lid = parts
    split_z = body.bbox()[5] - float(d2.lid_joint.get("lip_height", 3.0))  # top of the body wall minus lip
    # make the lid a deep tray: add walls around its lip region down to the split
    outline = _board_face(board, 0.0)
    wall_ring = extrude(_offset_face(outline, design.clearance + design.wall) - _offset_face(outline, design.clearance), amount=6.0)
    deep = Pos(0, 0, -6.0) * wall_ring
    lid.solid = lid.solid + deep
    lid.notes.append("clamshell: lid extended into a 6 mm tray; snap hooks are not generated (add via manual_cutouts/custom script)")
    return [body, lid]


def build_open_frame(board: Board, design: Design) -> list[Part]:
    """Bare mount: floor plate with standoffs on the mounting holes, no walls, no lid."""
    mp = _mount_params(design)
    standoff = design.board_standoff
    plate = extrude(_offset_face(_board_face(board, 0.0), 2.5), amount=design.floor)
    holes: list[dict] = []
    for h in board.holes:
        plate = plate + cylinder(mp["boss_d"], standoff, (h.x, h.y, design.floor))
        if mp["type"] != "none":
            plate = plate - cylinder(mp["pilot_d"], design.floor + standoff + 0.01, (h.x, h.y, 0.0))
        holes.append({"x": h.x, "y": h.y, "d": h.d, "z0": 0.0, "z1": design.floor + standoff, "kind": "board", "boss_d": mp["boss_d"]})
    return [Part("frame", plate, role="frame", holes=holes)]


BUILDERS: dict[str, Callable[[Board, Design], list[Part]]] = {
    "box_lid": build_box_lid,
    "clamshell": build_clamshell,
    "open_frame": build_open_frame,
}
