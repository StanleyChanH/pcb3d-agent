# JLC Capabilities (嘉立创工艺能力)

Numbers verified 2027-01-01 against https://jlcpcb.com/capabilities unless a
field cites another URL. Machine-readable copy:
`.pcb3d/kit/rules/jlc-capabilities.yaml`. If JLC changes capabilities,
re-verify and update both files (cite the source URL per changed field).

## Rigid PCB profiles (no flex)

| Parameter | standard_2layer | standard_4layer | advanced (HDI) |
|---|---|---|---|
| min trace / space | 0.10 / 0.10 mm | 0.09 / 0.09 mm | 0.075 / 0.075 mm (HDI class) |
| min finished drill | 0.15 mm (0.2 preferred) | 0.15 mm | 0.10 mm ("more costly") |
| min via pad | drill + 0.10 mm (0.15 preferred) | same | 0.20 mm microvia |
| min annular ring (PTH) | 0.18 mm abs (0.25 rec, 2L 1oz) | 0.15 mm (ML 1oz) | 0.075 mm microvia only |
| board size | 3×3 – 670×600 mm | 3×3 – 663×593 mm | 5×5 – 576×469 mm |
| thickness options | 0.4/0.6/0.8/1.0/1.2/1.6/2.0 mm | same | same; ≥ 2.5 mm = 12+ layers only |
| copper (outer) | 1 / 2 / 2.5 / 3.5 / 4.5 oz | 1 / 2 oz | 1 / 2 oz |
| copper (inner) | n/a | 0.5 / 1 / 2 oz | 0.5 / 1 / 2 oz |
| impedance control | no | yes, ±10% (±5% special) | yes |
| solder mask bridge | 0.10 mm green/red/yellow/blue/purple (1 oz); 0.13 black/white; 0.20 @ 2 oz | same | same |
| silkscreen line / text | 0.15 mm / 1.0 mm (width:height 1:6) | same | same |
| copper→edge routed / V-cut | 0.20 / 0.40 mm | same | same |
| min SMD pad / pad-to-pad | 0.25×0.25 mm / 0.15 mm | same; pad-to-trace 0.09 (BGA) | BGA min 0.2 mm, 0.2–0.25 pads need ENIG |
| castellated edges | board min 10×10 mm | same | same |
| heavy-copper trace min (2 oz) | 0.16 mm | 0.15 mm | — |

Notes:
- "Min drill 0.1 mm for 2+ layer" exists but JLC marks it more costly — design
  to 0.15 mm (0.2 preferred) in standard profiles.
- Via hole-to-hole 0.2 mm; pad hole-to-hole 0.45 mm.
- Microvias 0.1 mm only for boards ≤ 1 mm thick with ENIG/OSP.

Sources: https://jlcpcb.com/capabilities (Traces, Drilling, Vias, Annular
rings, Board size, Thickness, Copper weight, Soldermask, Silkscreen, Copper to
edge clearance, SMD, BGA, Impedance control tables).

## SMT assembly service

| Item | Value |
|---|---|
| min SMD pad | 0.25 × 0.25 mm |
| parts per board | check the order page (economic/standard tiers differ) |
| Extended parts | per-part engineering fee + per-piece loading fee (numbers change — read the checkout page before promising costs) |
| Basic parts | no loading fee |
| parts excluded | see the JLC assembly page; check every part is assembly-eligible before export |

Source: https://jlcpcb.com/help/article/How-to-order-PCB-assembly

## Panelization (assembly panels)

| Item | Value | Source |
|---|---|---|
| process edge (rails) | 5 mm | https://jlcpcb.com/help/article/specifications-for-adding-process-edges-and-positioning-holes |
| tooling holes | 2 mm diameter | same |
| fiducials | 1 mm diameter, 3.85 mm from panel edge | same |
| board-to-board spacing | ≥ 2 mm for assembly panels (mouse-bite/tab panels; 1.2 mm is the practical floor, not a target). V-cut panels: 0 mm — sub-boards share the cut line | https://jlcpcb.com/help/article/pcb-panelization + mouse-bite guides |
| V-cut | straight lines across the whole panel; min panel 70×70; parallel V-cuts ≥ 2 mm apart; ≤ 25 lines per side; not on 0.4 mm boards; not with Economic assembly | https://jlcpcb.com/help/article/pcb-panelization |
| Panel by JLC | adds fiducials + tooling holes on the rails automatically; fiducials NOT added per sub-board; accepts rectangular/round single boards; > 5 different designs merged in one Gerber charged as separate designs (max 10) | https://jlcpcb.com/help/article/pcb-panelization |
| assembly panel max | 250 × 250 mm | https://jlcpcb.com/blog/pcb-depaneling-guide |

Common myth corrected: a "3 mm tooling hole" and a "5.5 mm board-to-board
spacing" are NOT JLC requirements — the spec is 2 mm tooling holes and ≥ 2 mm
spacing (V-cut = 0 mm).

## Cost traps (design around them)

Extended parts · via-in-pad (needs plugging) · impedance control · drills
< 0.15 mm · thickness ≥ 2.5 mm (12+ layers) · castellated edges (10×10 min
board) · small-board V-cut (side ≤ 15 mm surcharge) · merged designs > 5 ·
black/white mask (bridge limit rises to 0.13 mm) · heavy copper > 2 oz.

Full list with mitigations: `kit/rules/jlc-capabilities.yaml → cost_traps`.
