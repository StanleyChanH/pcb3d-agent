# Cutouts: auto from board.json + manual_cutouts

## Auto cutouts (the default)

With `cutouts: auto`, `build.py` derives one wall opening per entry of
`board.json → connectors[]`:

- position: connector `center` projected onto the wall named by `edge`
  (`left`/`right` = min/max X ends, `bottom`/`top` = min/max Y edges of the board);
- opening size: connector `size` [w, h] (w along the edge, h = opening height);
- pocket depth: connector `depth` (from the outer wall face inward).

So most enclosures need zero manual cutout work — the quality lives in board.json
(datasheet-derived `size`/`depth`, correct `edge`; owned by the board-interface skill, its
connectors-and-edges.md reference has the sizing tables). Add 0.2–0.4 mm per side if you
override sizes yourself (loose fit per fdm-defaults).

## manual_cutouts

Everything else: buttons, LED windows, switch actuators, vent slots, cable pass-throughs,
probe holes.

```yaml
manual_cutouts:
  - part: body            # body | lid
    face: front           # top | bottom | left | right | front | back
    shape: rect           # rect | circle
    center: [x, y]        # see convention below
    size: [w, h]          # rect: [w, h]; circle: a number d
    depth: null           # null = through; or a mm pocket depth
```

Face-to-board mapping (kit convention; verify against `build.py` if in doubt):

| `face` | part | 1st center coordinate | 2nd center coordinate |
|---|---|---|---|
| `top` / `bottom` | lid / body floor | board X | board Y |
| `left` / `right` | body walls at board min X / max X | board Y (position along the edge) | height above floor |
| `front` / `back` | body walls at board min Y / max Y | board X (position along the edge) | height above floor |

`front` = the board's bottom edge side (min Y), `back` = top edge side (max Y), matching
board.json `edge` naming. `size: d` (a number, not a list) means a circle of diameter d.
`depth: null` cuts through the wall; a number makes a pocket (e.g. an LED window behind a
diffuser: depth 0.6).

### Examples

```yaml
# tactile button actuator through the lid (SW1 at board [24.0, 15.0]):
- { part: lid, face: top, shape: circle, center: [24.0, 15.0], size: 3.2, depth: null }

# power LED window in the front wall, 3 mm above the floor:
- { part: body, face: front, shape: circle, center: [6.0, 3.0], size: 3.0, depth: null }

# vent slots along the back wall:
- { part: body, face: back, shape: rect, center: [8.0, 6.0], size: [12.0, 2.0], depth: null }
```

## Placement rules

- Buttons: actuator hole = button cap diameter + 0.2–0.4 mm; hole center exactly on the
  component center from board.json; the printed cap/plunger is a custom-script job
  (custom-scripts.md) — the hole alone leaves the button reachable.
- LEDs: hole diameter = LED lens dia + 0.3, or a 0.6 mm pocket with the LED recessed for a
  diffused look.
- Edge of wall: keep any cutout >= 2 mm from wall corners and >= 1 mm from other cutouts
  (walls must stay >= 0.8 mm between features).
- Heights: side cutouts sit at component height above the floor: `floor + component z`;
  read the z from board.json `height` (datasheet-corrected ones).
- Vents: slots >= 2 mm wide print cleanly vertically; a row of 2 mm slots beats a mesh of
  tiny holes (min feature 0.8 mm rule).
- Through-hole count: each through cutout adds a topological handle to the mesh — see the
  euler-number caveat in 3d-print-dfm/references/gates.md.
