# Placement (布局)

## First: outline, holes, keep-outs (Step 1 of the SKILL)

| Item | Rule |
|---|---|
| outline | closed polyline, layer 11; `pcb outline --rect x,y,w,h --unit mil` |
| mounting holes | 3.2 mm for M3; keep ≥ 2.5 mm from board edge; 0.5 mm copper keep-out around; designators H1…; positions go into `enclosure/board.json → mounting_holes` |
| connectors | at board edges, oriented outward; record `edge` per connector (left/right/top/bottom) for board.json |
| antenna | module antenna at a board corner/edge, keep-out per module datasheet; record bbox in board.json keepouts |

## The imported-components trap

`pcb import` lands components OUTSIDE the outline, and the native PCB DRC does
NOT flag out-of-outline components. After every import:

1. `pcb components` — list everything with x/y/layer.
2. Move each component inside the outline with `pcb place`.
3. At acceptance, `tools/verify/jlc_lint.py` re-checks out-of-outline
   components independently — zero tolerance.

## Floorplan method (top-down, then refine)

1. **Block anchors first**: MCU center-ish, power input (USB/regulator) at the
   source edge, debug header at a reachable edge, antenna module at its
   corner. Get these wrong and everything downstream re-routes.
2. **Route around the floorplan mentally**: can the USB pair reach the MCU
   without crossing the power path? Can the crystal sit adjacent to the MCU?
   If not, move the anchor now.
3. **Per-block cluster**: each schematic block (recipe) becomes a cluster:
   MCU + its decoupling caps + pull-ups within a courtyard or two.
4. **Decoupling at pins**: each 100 nF within ~2 mm of its VDD pin, via to
   GND at the cap pad. This is a hard placement rule, not a suggestion.
5. **Interfaces at edges**: connectors flush to the edge, ESD/TVS parts
   between connector and the rest, in that order along the signal path.
6. **Thermal**: LDOs/dissipating parts away from crystals, sensors and
   temperature-sensitive analog; give them copper area (pour connects).
7. **Assembly/courtyard**: ≥ 0.25 mm courtyard-to-courtyard between different
   parts; 0402/0603 parts ≥ 0.4 mm apart edge-to-edge for pick-and-place;
   nothing within 0.3 mm of the outline; silkscreen never on pads.

## Orientation discipline

| Part class | Orientation rule |
|---|---|
| ICs | same rotation where possible; pin-1 dots visible in silkscreen |
| 2-pad passives | horizontal or vertical consistently per region (reflow-friendly) |
| connectors | only at edges, only facing out |
| buttons | accessible from enclosure; record in board.json as kind=button |
| LEDs | face the enclosure cutout/light pipe; record in board.json |

## Commands

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb components
node .pcb3d/kit/tools/lceda/lceda.mjs pcb place --designator U1 --x 2000 --y 1500
node .pcb3d/kit/tools/lceda/lceda.mjs pcb place --designator J1 --x 2000 --y 60 --bottom --rotation 90
node .pcb3d/kit/tools/lceda/lceda.mjs pcb save
```

## Placement acceptance (before routing)

- [ ] every component inside the outline (`pcb components` eyeball + later jlc_lint)
- [ ] floorplan matches the block list; no block orphaned in a corner
- [ ] every decoupling cap at its pin (name-net ↔ cap adjacency)
- [ ] connectors on edges with correct `edge` value planned for board.json
- [ ] mounting holes placed and recorded; antenna keep-out recorded
- [ ] courtyards clear (≥ 0.25 mm); silkscreen not on pads
- [ ] `pcb save` done; screenshot for the placement gate if required
