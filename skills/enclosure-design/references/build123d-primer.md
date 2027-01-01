# build123d primer for agents (algebra mode)

build123d models in this kit are mm, Z up. Two APIs exist: builder mode (contexts and
`Builders`) and **algebra mode** (plain operators). For agent-written scripts prefer
**algebra mode** — it is shorter, branch-free, and diffs cleanly.

## Core algebra-mode moves

```python
from build123d import *   # Box, Cylinder, Rectangle, Circle, Pos, Plane, Axis, extrude, ...

# primitives are centered on the origin by default
body = Box(40, 25, 12)                      # 40 x 25 x 12 mm box, centered

# position with Pos(...) * shape  (a Location multiplied by a part moves it)
boss = Pos(5, 5, 6) * Cylinder(radius=4, height=12)          # centered -> shift up by h/2
pilot = Pos(5, 5, 4.5) * Cylinder(radius=2.1, height=9)

# booleans are + and -
part = body + boss - pilot

# sketches extrude; sketch-level booleans happen BEFORE extrude (cheaper, cleaner walls)
plate = extrude(Rectangle(40, 25) - Circle(2.1), amount=2.0)   # plate with a hole, Z up
lip = extrude(Rectangle(38, 23), amount=2, dir=(0, 0, -1))     # extrude downward
```

| Need | Algebra mode |
|---|---|
| move/rotate | `Pos(x, y, z) * shape`, `Rot(x, y, z) * shape` (compose: `Pos(...) * Rot(...) * shape`) |
| add / cut | `a + b` / `a - b` (also `a & b` intersection) |
| sketch boolean | `Rectangle(w, h) - Circle(r)` then `extrude(..., amount)` |
| offset shell / wall | `offset(solid, amount)`; hollow: `solid - Pos(...) * scaled_copy` or `offset(solid, -wall)` |
| fillet / chamfer | `fillet(edges, radius)`, `chamfer(edges, length)` on the FINAL solid |
| text | `extrude(Text("blink", font_size=4), amount=0.6)` embossed on a face |
| measure | `shape.volume`, `shape.bounding_box()`, `shape.is_valid()` |
| export | `export_step(solid, "path.step")`, `export_stl(solid, "path.stl")` |

## Fillet/chamfer selection pitfalls (the usual time sinks)

1. **Order**: fillet/chamfer the final solid, after all booleans; edges you captured earlier
   are stale references after a boolean.
2. **Selection by query**, not by index:
   `part.edges().filter_by(Axis.Z)` (vertical edges), `.filter_by(Plane.XY)` (bottom face
   edges), `.group_by(Axis.Z)[-1]` (topmost group). Print `len(edges)` before filleting —
   filleting the wrong 200 edges ruins the part silently.
3. **Radius < wall/2**: a 2 mm wall cannot take a 1.5 mm fillet through it. Keep fillet
   radius <= min(wall, feature)/2, and fillet the OUTSIDE corners before hollowing.
4. **Chamfer direction** follows the edge's face normals — a chamfer on a boss top eats into
   the lead-in you wanted; verify in the render, not by faith.
5. Failing fillet = almost always an edge set that touches itself after the operation;
   reduce the radius or split the selection.

## Things that bite agents

- Units are already mm — do not scale anything.
- `Cylinder(height=...)` is centered; `Pos(x, y, height/2) *` puts its base at z=0.
- `extrude(sketch, amount=...)` goes +Z from the sketch plane; pass `dir=` or build on
  `Plane` objects (`Plane.XY.offset(z)`) for other directions.
- Boolean chains are cheap; nested `Part + Part - Part + ...` is the intended style — no
  builder context needed.
- Keep parts as separate solids per output name (body, lid); return them separately from
  `build()` (custom-scripts.md) — `build.py` exports one STEP+STL pair per returned Part.
- Validate before export: `assert solid.is_valid() and solid.volume > 0`.

## Exact exports used by the kit

```python
from build123d import export_step, export_stl
export_step(solid, "enclosure/build/body.step")
export_stl(solid, "enclosure/build/body.stl")     # STL is what check_mesh.py / the printer see
```

(This primer documents library-level usage; the kit's own helper wrappers are described in
custom-scripts.md and must be verified against
`.pcb3d/kit/tools/enclosure/pcb3d_enclosure/__init__.py`.)
