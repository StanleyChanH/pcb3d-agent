# Fabrication notes — blink

Everything needed to fill in the JLCPCB order page. Numbers come from the verification evidence
(`.pcb3d/evidence/gerber.json`, `bom.json`, `verify-report.json`), not from memory.

## Files to upload

| File | Upload as |
|---|---|
| `blink_Gerber.zip` | Gerber file (contains Gerber layers + Excellon drills: `Drill_PTH_Through.DRL`, `Drill_NPTH_Through.DRL`, `Drill_PTH_Through_Via.DRL` — the via hits are duplicated in the PTH file by EDA convention; the JLCPCB viewer merges them, confirm the drill count in the preview) |
| `blink_BOM.xlsx` | BOM (PCB assembly) |
| `blink_CPL.xlsx` | CPL / pick-and-place (PCB assembly) |

## Board parameters

| Parameter | Value | Source |
|---|---|---|
| Dimensions | 29.997 × 19.99 mm (order as **30 × 20 mm**) | gerber.json → board |
| Layers | 2 | board.json → copperLayers; Gerber has GTL/GBL only |
| Thickness | 1.6 mm | board.json → stackup (1.51 mm core + 2 × 0.035 copper + mask) |
| FR-4 / copper | FR-4, 1 oz | design default |
| Min trace / space | 0.254 mm (10 mil) / DRC-clean (0.152 mm rule) | gerber.json → min_trace_mm; pcb-drc.json |
| Annular rings | vias 0.25 mm (0.8 / 0.3 mm); USB-C shell slots 0.30 mm (1.2 / 0.6 mm) — JLC minimum 0.18 mm, recommended 0.25 mm | gerber.json → annular_rings |
| Min drill (finished) | 0.305 mm (vias, 3×); 0.6 mm slots (USB-C shell, 4×); 0.7 mm NPTH (2× locating); 3.2 mm NPTH mounting (4×) | gerber.json → drills |
| Copper to board edge | ≥ 0.406 mm (GND pour inset 16 mil from the outline) | gerber.json → copper_to_edge |
| Copper pour | GND on top (23 regions) and bottom (17 regions), solid fill, islands removed | gerber.json → layers.*.copper_areas |
| Solder mask | Green (any colour works; no fine-pitch ICs) | — |
| Surface finish | HASL (no flatness requirement) | — |
| Silkscreen | White, top + bottom | — |
| Via process | Tenting (default); no via-in-pad | — |
| Impedance control | No | — |
| Panelization | None (single 30 × 20 mm board, ≥ 20 × 20 mm accepted) | — |
| Castellated / plated edges | No | — |
| Half-hole / edge plating | No | — |

Verify report: `.pcb3d/evidence/verify-report.json` → `ok: true` (bom, cpl, gerber, netlist, jlc_lint,
fab_package, board, cross_check, enclosure).

## Assembly (PCBA)

| Item | Value |
|---|---|
| Assembly side | Top only (CPL `Layer` = T for all 5 parts) |
| Parts | D1 C2286 (Basic), R1/R2 C23186 (Basic ×2), R3 C21190 (Basic), **J1 C2765186 (Extended — loading fee)** |
| Extended parts | 1 line (J1, USB-C 16P receptacle SHOU HAN TYPE-C 16PIN 2MD(073)) |
| Stencil | Not needed for 5 parts (not ordered) |
| Confirm parts placement | Yes — check the CPL preview; CPL origin = EDA origin (board bottom-left at (50.8, 50.8) mm in EDA coordinates; JLCPCB's viewer uses the Gerber outline origin, offsets are applied automatically) |

## Known warnings reviewed and accepted

| Warning | Why accepted |
|---|---|
| `J1 body is 0.105 mm from the board edge` (jlc-lint) | edge connector by design; all pads are inside the outline (copper-to-edge ≥ 0.406 mm, pad copper ≥ 0.889 mm) |
| `CHECKFLOATPIN` on J1 A6/A7/B6/B7/A8/B8 (sch-drc) | USB data lines unused in this design (spec D3) |
| Silkscreen designator text 0.65 mm high (review P-003 / N-003) | below JLC's specified 1.0 mm minimum text height; accepted as a risk — the designators are supplementary on a hand-assembled 5-part board, so the expected outcome is reduced legibility, not a fabrication failure. Bump the silkscreen text to ≥ 1.0 mm before a production order |
| GND pour to NPTH mounting-hole clearance 0.358 mm (review N-001) | above JLC's ~0.3 mm hole-to-copper floor, below the kit's 0.5 mm default; accepted for this export — raise the pour's hole clearance rule on the next revision |
| `blink.pdf` has 6 pages, some of them empty frames (review S-004) | the EDA's PDF export emits the schematic sheet plus one page per PCB layer; layers without geometry (e.g. bottom silkscreen) come out empty — expected |

## Review history

| Round | Finding | Action |
|---|---|---|
| 1 | P-001 (P1): via annular ring 0.153 mm < 0.18 mm | via rule raised (0.82/0.3 mm), all vias resized to 0.8/0.3 mm → ring 0.254 mm; `gerber_check.py` now fails on `GER-ANNULAR-RING` |
| 1 | P-002 (P2): no GND pour | pour borders rebuilt from vertex lists (the `'R'` shortcut never fills) → GND pour on both layers |
| 1 | P-004 / P-007 (P2): dead-end vias, slivers, CC1 spur | `pcb prune-stubs` (3 vias, slivers, spur) + re-route of VBUS/CC1 |
| 1 | P-011 (P2): lid text missing | engraving moved to the lid's top face (`design.yaml → text`) |
| 2 | N-002 (P2): `gerber.json` layer extents overstated by the largest aperture | extents now use each object's own aperture; the reviewer's own sweep found zero copper outside the outline |

## STOP

The agent stops here. Ordering, preview confirmation and payment are done by the human.
