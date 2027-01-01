# FDM rules — the numbers and how to comply

All thresholds are machine-readable in `kit/rules/fdm-defaults.yaml`
(schema `pcb3d/fdm-defaults.v1`); `check_fit.py` / `check_mesh.py` read that file, so the
skill and the rules must change together. Numbers assume a sane 0.4 mm nozzle, 0.2 mm
layers, PLA/PETG.

## Rule table

| Rule | Number | Why | How to comply |
|---|---|---|---|
| Max unsupported overhang | 45 deg from vertical (`max_overhang_deg`) | layers beyond 45 deg have nothing to sit on | add 45 deg chamfers under bosses and lips; split the part; or orient so the face prints vertically |
| Max bridge | 10 mm (`max_bridge_mm`) | longer spans sag and droop strands | put a chamfered support rib, a corner post, or re-orient; a 0.5 mm raised lip can act as a bridge anchor |
| Min feature | 0.8 mm (`min_feature_mm`) | below ~2 line widths features vanish or fuse | walls, pins, gaps >= 0.8; pins that must survive: >= 2.4 mm dia |
| Min wall | 0.8 mm (`min_wall_mm`); structural 1.6–2.4 (`structural_wall_mm`) | 2 perimeter lines minimum; bosses and clips need mass | set wall/floor/lid accordingly; use multiples of 0.4 (line width) so slicers fill cleanly |
| Hole oversize | +0.2–0.4 mm (`hole_oversize_mm` 0.3) | extrusion lines shrink holes; perimeter overlap closes them | design the MODEL hole oversized (M3 clearance -> 3.4); for precision holes use polyholes (12+ sided polygon) |
| Horizontal hole > 10 mm | teardrop the ceiling | flat hole ceilings are bridges | replace the top arc with a 45 deg teardrop point (self-supporting); also for slots and cable pass-throughs |
| Embossed text | stroke >= 0.8 mm, depth >= 0.4 mm (`text`) | thin strokes break; shallow text vanishes under epoxy of layer lines | `Text(...)` with font_size >= 3 mm usually keeps strokes >= 0.8; emboss (raised) on vertical faces or top-facing surfaces; engraved = recessed, needs >= 0.8 depth to survive ironing |
| PCB slot | 1.9–2.0 mm for 1.6 mm board (`pcb_slot_mm`) | board must slide with clearance but not rattle | see tolerances.md; entry chamfer 0.5 mm |
| Clearance floors | components >= 0.5 mm (`min_component_clearance_mm`); interference must be 0 (`min_interference_mm3: 0.0`) | fit gate thresholds | enforced by check_fit.py, not negotiable |

## Overhang and bridge playbook

| Feature that violates | Fix in order of preference |
|---|---|
| boss pilot hole printed as horizontal hole | orient boss vertical (hole up) |
| horizontal hole > 10 mm | teardrop |
| long flat ceiling over cavity | orient open-side-down (cavity becomes the bed face) |
| snap clip printed flat | orient so the beam bends along Z (print-orientation.md) |
| steep lip underhang | 45 deg chamfer; the chamfer is also the assembly lead-in |
| corner overhang > 45 deg | fillet the corner or accept support OUTSIDE the part (never inside the PCB cavity) |

## Text and branding

- Emboss (raised) beats engrave: no ironing needed, survives slight under-extrusion.
- On a vertical wall: orient the face to the front, mirror-check — text on inside faces must
  be mirrored before embossing.
- On the lid top face: emboss 0.4–0.6 mm; add 0.4 mm fillet on text edges only if the font
  is thick enough to survive it.
- Do not put text where it would bridge over a cutout.

## Rules vs gates: who checks what

| Rule | Enforced by |
|---|---|
| wall thickness >= min | check_fit.py (wall thickness check) |
| watertight / volume / bbox | check_mesh.py |
| interference == 0, clearance >= 0.5, boss alignment | check_fit.py |
| overhang / bridge / teardrop / text | NO gate catches these reliably — slice_check estimates print time; the agent enforces them by reviewing renders (this is a human-in-the-loop check; look at all four views) |
