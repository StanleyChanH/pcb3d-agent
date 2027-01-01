# Tolerances: per-face clearances, press fits, PCB slots

FDM parts come off the printer 0.1–0.3 mm oversize on horizontal faces (extrusion line
width + first-layer squout), and holes print 0.2–0.4 mm small. All numbers here are mirrored
in `kit/rules/fdm-defaults.yaml` (`clearance:`, `hole_oversize_mm`, `pcb_slot_mm`).

## Per-face clearance table

| Fit | Between printed faces | Number (per face) | Use for |
|---|---|---|---|
| sliding | moving or often-separated | 0.2–0.3 mm (rules: 0.25) | lids, lips, sliding covers |
| loose | rarely separated, sloppy ok | 0.3–0.5 mm (rules: 0.4) | covers, connector pockets, snap receptacles |
| press (interference) | meant to grip | 0.05–0.1 mm interference per face (rules: 0.08) | magnets, pressed pins, bearings |
| PCB slot | board edge in printed slot | slot = board + 0.3–0.4 total | see slots below |

"Per face" means each mating surface gets the value: a tongue-and-groove pair with 0.25 per
face ends up 0.5 apart overall on one axis and correct on the other.

## Holes

- Design printed holes **oversized by 0.2–0.4 mm** (rules: 0.3). A nominal M3 clearance
  hole: 3.4 mm printed.
- Polyholes: model the hole as a many-sided polygon (12+ sides) sized to the chord, not a
  low-poly circle — STL facetization makes low-poly "circles" oval and small.
- Small horizontal holes (< 10 mm) print ovals too; oversize handles it. Horizontal holes
  > 10 mm need teardrops (3d-print-dfm fdm-rules.md).
- Screw clearance holes: M3 -> 3.4; M2.5 -> 2.9; M4 -> 4.4.

## PCB slots and board fit

| Item | Number |
|---|---|
| 1.6 mm PCB in a slot | slot 1.9–2.0 mm (rules: 1.95) |
| 0.8/1.0/2.0 mm PCB | board thickness + 0.3–0.4 |
| slot capture depth | 2–3 mm |
| slot entry chamfer | 0.5 mm x 45 deg |
| board-to-inner-wall XY | `clearance` 0.3–0.5 (design.yaml; 0.5 default) |
| above tallest component | `clearance_top` = max height + 1–2 mm (min 0.5 per fit rules) |
| below board | `board_standoff` (3–5 mm); also clears bottom-side pins |

## Shrinkage and temperature

| Material | Shrinkage (typical) | Consequence |
|---|---|---|
| PLA | 0.3–0.5% | negligible below 100 mm; ignore |
| PETG | 0.4–0.8% | parts > 150 mm: add 0.2–0.5 mm to outside dims or split the part |
| ABS/ASA | 0.8–1.5% | enclosure-scale parts distort; use draft angles, print enclosed, expect looser fits — bias to `loose` |

Typical handbook values — measure YOUR printer: print a 20 mm calibration cube and a
3.4 mm hole, then adjust. Big flat lids bow; keep lids <= ~120 mm on one side or stiffen
with a lip + rim.

## Tolerance stack advice

- Fits between two printed parts: both surfaces are imperfect — never assume machined-grade
  fit; the clearances above already budget for FDM.
- Fits printed-part to PCB: PCBs are +/-0.1 mm; use the slot/board numbers, not slip fits.
- When `check_fit.py` reports `min_clearance` just above 0.5: fine. Below 0.5: raise the
  design clearance — the gate target is fdm-defaults `min_component_clearance_mm: 0.5`.
