# JLC Design Rules (嘉立创工艺规则)

Values below are verified 2027-01-01 against https://jlcpcb.com/capabilities
(machine-readable copy: `.pcb3d/kit/rules/jlc-capabilities.yaml`; project
defaults: `.pcb3d/kit/rules/design-rules-defaults.yaml`). Re-verify after any
JLC capability change.

## Capability minimums vs kit defaults

| Parameter | JLC min (2L) | JLC min (4L+) | kit default | Margin |
|---|---|---|---|---|
| trace width | 0.10 mm | 0.09 mm | 0.25 mm | 2.5× |
| trace space | 0.10 mm | 0.09 mm | 0.20 mm | 2× |
| finished drill | 0.15 mm (0.2 preferred) | 0.15 mm | 0.30 mm | 2× |
| via pad / drill | ring ≥ 0.18 mm (2L 1 oz), 0.25 mm recommended | ring ≥ 0.15 mm (ML) | 0.80/0.30 | ring 0.25 mm |
| annular ring (PTH) | 0.18 abs min, 0.25 rec (2L 1oz) | 0.15 min (ML 1oz) | 0.25 mm | = recommended |
| copper→edge (routed) | 0.20 mm | 0.20 mm | 0.30 mm | 1.5× |
| copper→edge (V-cut) | 0.40 mm | 0.40 mm | 0.40 mm | none — hard floor |
| SMD pad | 0.25 × 0.25 mm | same | — | footprints must clear |
| pad-to-pad (diff nets) | 0.15 mm | 0.15 mm | 0.20 mm | 1.3× |
| solder mask bridge | 0.10 mm green 1oz (0.13 black/white) | same | 0.10 mm | fine-pitch OK green |
| silkscreen line / text | 0.15 mm / 1.0 mm | same | same | text height ≥ 1 mm |
| board size | 3×3 min, 670×600 max | 3×3 / 663×593 | — | castellated: 10×10 min |

Annular-ring note: the 0.18 mm absolute minimum / 0.25 mm recommendation apply to
vias on 2-layer 1 oz boards as well (JLC capabilities, "Annular rings", verified
2027-01-01). The EDA rule set's own default via (0.61/0.30 mm → 0.15 mm ring) is
**below** that minimum and the native DRC does not compare it with a fab limit, so
raise the via rule (`pcb rules`) before routing and let `gerber_check.py`
(`GER-ANNULAR-RING`) verify the export.

## 2 oz copper (if you choose it)

Trace minimum rises to 0.16 mm (2-layer) / 0.15 mm (multilayer). Solder mask
bridge rises to 0.20 mm any color — fine-pitch parts become a problem. Prefer
pours over heavy copper for current paths.

## Setting the rules in EasyEDA Pro

Set in 设计规则 (Design Rules) BEFORE routing, and keep them identical to
`design-rules-defaults.yaml` so the reviewer can diff:

| Rule field | Value |
|---|---|
| default net class | width 0.25 mm, clearance 0.20 mm |
| power class | width per `trace_width.py` (start 0.50 mm), clearance 0.20 mm |
| GND | handled by pour, stub width 0.50 mm |
| via | pad 0.6 mm / drill 0.3 mm |
| board edge clearance | 0.30 mm (routed) / 0.40 mm where V-cut planned |
| silkscreen-to-pad | 0.20 mm |
| courtyard overlap | 0.25 mm |

Record what you actually set in the project docs — the reviewer must be able
to re-derive the rules from files, not claims.

## Cost traps to design around (jlc-capabilities.yaml `cost_traps`)

Extended parts → via-in-pad → impedance control → drills < 0.15 mm →
thickness ≥ 2.5 mm → castellated edges (10×10 min board) → many merged designs
in one panel. Each has a mitigation in the rules file; check the BOM and
geometry against the list before fab export.

## Panelization quick facts (assembly service)

5 mm process edges; 2 mm tooling holes; 1 mm fiducials (3.85 mm from panel
edge) — "Panel by JLC" adds fiducials/tooling on rails automatically; ≥ 2 mm
spacing between boards on an assembly panel (V-cut panels: 0 mm, boards share
the cut line); V-cut needs standard assembly, min panel 70×70. Details:
`skills/fab-jlcpcb/references/jlc-capabilities.md`.
