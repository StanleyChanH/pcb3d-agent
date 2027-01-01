# Mounting: heat-set inserts, self-tapping screws, snap-in clips, board standoffs/slots

Board mounting fixes the PCB inside the enclosure; lid screws are covered in lid-joints.md.
All diameters below are **printed hole** diameters in mm and are mirrored in
`kit/rules/fdm-defaults.yaml` (`heat_set_insert`, `self_tap`, `pcb_slot_mm`).

## heat_set_m3 (default choice)

Brass heat-set insert melted into a printed boss (soldering iron ~200 °C, press slowly).

| Parameter | Value | Why |
|---|---|---|
| pilot hole | 4.0–4.2 mm (rules: 4.2) | insert knurls bite 0.3–0.5 mm of plastic |
| boss OD | >= 8.0 mm | >= 2 mm of plastic around a 4.2 mm pilot; resists pull-out and torque |
| boss depth | insert length + 0.5 mm | blind hole; M3x4 insert -> 4.5 mm depth; the extra 0.5 mm catches melt |
| screw clearance (mating part) | 3.4 mm | design.yaml `mounting.screw_clearance` |
| screw | M3; length = insert length + clamped thickness | e.g. 4 mm insert + 1.6 lid + lip -> M3x8 |

Boss geometry rules: print solid (no infill traps), add a 0.5 mm x 45 deg lead-in chamfer,
keep the boss >= 2 mm from walls so perimeters stay round, and orient bosses **vertically**
(pilot up) when printing body-open-side-down. Heat-set is serviceable and strip-resistant:
prefer it whenever the unit will be opened more than a few times.

```
boss cross-section (body, printed pilot up):
   ┌──────── 8.0 ────────┐
   │  ┌───── 4.2 ────┐   │   depth 4.5 (blind, flat bottom)
   │  │              │   │   M3x4 brass insert melts in flush
```

## self_tap_m3

Screw cuts its own thread into a printed pilot. Cheaper, fewer parts, but wears out after
~10 open/close cycles in PLA.

| Parameter | PLA | PETG | Why |
|---|---|---|---|
| printed pilot | 2.9 mm | 2.8 mm | range 2.8–3.0; PETG creeps, go smaller |
| boss OD | >= 6 mm | >= 6 mm | less torque than inserts |
| engagement depth | >= 6 mm (2x screw dia) | >= 6 mm | pull-out strength |
| screw clearance (mating part) | 3.4 mm | 3.4 mm | |

Torque by hand + screwdriver snug only; PLA bosses strip around 0.5 Nm. Prefer
`heat_set_m3` for anything serviceable.

## snap_in (board clips, no hardware)

Cantilever clip holding the board edge or a rail. Starting geometry (mm):

```
wall                        board
  ││◄─ beam L=4..8, t=1.2..1.6 ─►│
  │╲ lead-in 30..45 deg          │
  │ ╲__________________          │
  │  ╲            ┌──┤◄─ catch 0.4..0.6
  │   ╲___________│   board edge / rail
  └─root fillet >= 0.5
```

| Parameter | Starting value |
|---|---|
| beam thickness `t` | 1.2–1.6 mm |
| beam length | 4–8 mm |
| catch (hook depth) | 0.4–0.6 mm |
| lead-in angle | 30–45 deg (board pushes in, tool or fingernail releases) |
| root fillet | >= 0.5 mm (stress riser kill) |
| release clearance | 0.1 mm on mating faces |

Rules: at least 2 clips on opposite edges (3+ for long boards); beam must flex
**perpendicular to the layer lines** — design the print orientation so the beam bends in the
Z direction of the print, not along the bed (layer shear peels clips off); one assembly,
no repeated snapping of PLA clips.

## Board standoffs and edge slots

| Method | Numbers | When |
|---|---|---|
| standoff bosses under mounting holes | standoff height `board_standoff` (3–5 mm); pilot per insert type above; positions exactly from board.json `mounting_holes` (check_fit verifies alignment) | boards with mounting holes — the default |
| PCB slots (board slides into printed rails) | slot width 1.9–2.0 mm for a 1.6 mm board (`pcb_slot_mm: {1.6: 1.95}`); slot depth 2–3 mm capture; entry chamfer 0.5 mm | boards WITHOUT mounting holes; clamshells; `board_standoff: 0` |
| rail + friction | rail face-to-face = board thickness + 0.2–0.3 | quick prototypes |

Slot rules: slots are through-features — remember the euler/through-hole caveat in the
3d-print-dfm gates; keep slot corners radiused (drill-like) or teardropped if horizontal;
two parallel slots on opposite edges hold the board flat; never sandwich the board between
boss and lid — leave `clearance_top` above the tallest component.
