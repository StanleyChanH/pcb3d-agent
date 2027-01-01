# Styles: box_lid | clamshell | open_frame

`design.yaml → style` selects the built-in template in `build.py`. All three read the same
board.json and produce parts that pass the same gates; they differ in how they open, how
they print, and how much plastic they use.

## Comparison

| | `box_lid` | `clamshell` | `open_frame` |
|---|---|---|---|
| Construction | floor + 4 walls, separate lid on top | two halves meeting at one perimeter parting line | base plate + standoffs + corner rails, no lid |
| Closure | screws into heat-set inserts (or snaps) | snap hooks, no hardware | nothing to close |
| Protection | dust, light handling | dust, better aesthetics | none — access is the point |
| Printability | body prints open-side-down; lid flat | both halves print open-side-down | flat base prints without supports |
| Plastic use | medium | medium-high (two wall sets) | lowest |
| Serviceability | good (screws) | ok (pry open at the notch) | best |
| Heat dissipation | poor–ok (add vents) | poor | excellent |
| Use when | default choice: sensors, controllers, anything mounted in a fixed spot | consumer-ish devices, pocket gadgets, tool-free assembly | dev boards, prototypes, hot parts, things you flash often |
| Avoid when | needs frequent opening and you hate screws | board must be sealed (dust/water) | transport, dirty environments, safety |

## Choosing in practice

1. Start from `box_lid` with heat-set inserts unless a requirement rules it out — it is the
   most forgiving to print and the cheapest to repair (strip a boss = glue in a bigger insert).
2. Choose `clamshell` when the user says "no visible screws", "snap it", or the device is
   pocket-sized; snaps need more design care (mounting.md clip geometry) and a stiffer wall
   around each clip.
3. Choose `open_frame` when cooling, header access, or iteration speed dominates; the board
   still mounts on the same heat-set/self-tap standoffs via board.json mounting holes.
4. Port count matters: many connectors on all four edges favors box_lid/clamshell (walls
   carry the cutouts); an open_frame with wall-mounted ports only makes sense with rails
   tall enough to carry them.

## Style parameters that actually differ

| Key | box_lid | clamshell | open_frame |
|---|---|---|---|
| `lid` | 1.6 (the lid plate) | 1.6 (top half's outer face) | 0.0 (no lid) |
| `board_standoff` | 3.0 typical | 0.0 typical (board slots into side rails instead) | 4.5 typical (insert + nut stack) |
| `lid_joint` | lip_screw_m3 or lip_snap | lip_snap | none |
| `mounting` | heat_set_m3 typical | snap_in typical | heat_set_m3 typical |
| `feet` | yes (protects desk, levels) | optional | yes (clearance for underside joints) |

See `examples/enclosure-recipes/` for complete commented files of each style.
