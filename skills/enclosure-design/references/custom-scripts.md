# Custom enclosure scripts (`build.py --python enclosure/enclosure.py`)

Built-in styles (`box_lid`, `clamshell`, `open_frame`) cover the common cases. Write a
custom script ONLY when the design cannot be expressed with the design.yaml knobs — e.g. a
shaped shell following a specific outline feature, a printed plunger above a button, or a
non-standard mount. The rest of the pipeline is unchanged: same gates, same outputs.

## The command

```
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py \
  --board enclosure/board.json --design enclosure/design.yaml \
  --out enclosure/build --python enclosure/enclosure.py
```

Your script replaces the built-in template; design.yaml still feeds `Design` (unused keys
are fine, needed keys should still be read).

## API (minimal, verify against the kit)

```python
# enclosure/enclosure.py
from pcb3d_enclosure import Board, Design, Part, box, cylinder, extrude_text

def build(board: Board, design: Design) -> list[Part]:
    ...
    return [
        Part("body", body_solid),
        Part("lid", lid_solid),
    ]
```

| Symbol | Shape | Notes |
|---|---|---|
| `Board` | object mirroring board.json | outline, thickness, mounting_holes, components, connectors, keepouts; units mm, origin = PCB origin, Y up |
| `Design` | object mirroring design.yaml | wall, floor, lid, clearance, clearance_top, board_standoff, mounting, lid_joint, cutouts, manual_cutouts, feet, text |
| `Part(name, solid)` | named solid tuple | one STEP+STL pair per part in `enclosure/build/`; names are filenames |
| `box`, `cylinder`, `extrude_text` | helper constructors | obvious geometry helpers; **exact signatures: verify against `.pcb3d/kit/tools/enclosure/pcb3d_enclosure/__init__.py` before relying on them** — build123d primitives (`Box`, `Cylinder`, `extrude`) are always safe fallbacks (build123d-primer.md) |

> The API above is the contract documented here; it is intentionally minimal. If the real
> `__init__.py` differs (extra helpers, different constructor args, dataclass fields),
> the kit source wins — read it first, then write the script.

## Skeleton

```python
from build123d import Box, Cylinder, Pos, Rectangle, Circle, extrude, fillet
from pcb3d_enclosure import Board, Design, Part   # kit API (see table above)

def build(board: Board, design: Design) -> list[Part]:
    L, W = 30.0, 20.0                      # from board outline extents in real code
    wall, floor = design.wall, design.floor
    inner = (L + 2 * design.clearance, W + 2 * design.clearance)

    outer = Pos(0, 0, (floor + 20) / 2) * Box(inner[0] + 2 * wall, inner[1] + 2 * wall, floor + 20)
    cavity = Pos(0, 0, floor + 10 + 0.01) * Box(inner[0], inner[1], 20)   # +0.01 avoids coplanar faces
    body = outer - cavity

    # board standoffs under every mounting hole (positions straight from board.json)
    for hole in board.mounting_holes:
        boss = Pos(hole.x, hole.y, design.board_standoff / 2) * \
               Cylinder(radius=4.0, height=design.board_standoff)
        pilot = Pos(hole.x, hole.y, design.board_standoff - 2.26) * \
                Cylinder(radius=2.1, height=4.5)   # heat-set pilot, blind
        body = body + boss - pilot

    assert body.is_valid() and body.volume > 0
    return [Part("body", body)]
```

## Rules for custom scripts

1. Derive ALL board geometry from `board` (outline extents, holes, connector centers) —
   never hard-code positions from a stale memory of the PCB.
2. Read tunables from `design` (wall, clearance, ...), not literals, so design.yaml stays
   the one knob file.
3. Keep coplanar boolean faces from touching exactly: offset cuts by 0.01 mm past the face.
4. One solid per returned `Part`; two disjoint solids in one Part fail the mesh gate.
5. Run the full loop after every edit: build -> check_fit -> check_mesh -> render
   (workflow.md). A custom script is code — syntax errors surface as build.py failures with
   a traceback; fix, rerun, do not cache by hand.
6. Fillet/chamfer last, with queried edge sets (build123d-primer.md pitfalls).
