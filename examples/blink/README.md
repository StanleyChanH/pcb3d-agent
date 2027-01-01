# blink — golden example of pcb3d-agent

A USB-C powered LED indicator designed **end-to-end through the kit** on a real LCEDA Pro 4.1.148
client (Windows): 5.1 kΩ CC1/CC2 sink signature, 1 kΩ series resistor, red 0603 LED, 30 × 20 mm
2-layer board, M3 mounting holes, parametric 3D-printed box with lid. Every stage of
`hw-workflow` was walked and gated with the files in this folder.

| Stage | Evidence | Result |
|---|---|---|
| `spec` | [`docs/spec.md`](docs/spec.md), [`docs/spec-nets.json`](docs/spec-nets.json) | requirements, blocks, power budget, expected nets |
| `schematic` | [`.pcb3d/evidence/sch-drc.json`](.pcb3d/evidence/sch-drc.json), [`hardware/exports/netlist.net`](hardware/exports/netlist.net) | 0 errors; 6 justified `CHECKFLOATPIN` (unused USB data pins); netlist = spec exactly |
| `schematic-review` | [`docs/review/schematic-review.md`](docs/review/schematic-review.md) | independent session, verdict in the file |
| `pcb-placement` · `pcb-routing` · `pcb-drc` | [`.pcb3d/evidence/pcb-drc.json`](.pcb3d/evidence/pcb-drc.json), [`hardware/exports/pcb.png`](hardware/exports/pcb.png), [`docs/review/pcb-review.md`](docs/review/pcb-review.md) | strict pass, 0 violations, 0 parts outside the outline, all 5 nets routed, GND pour on both layers; round-1 review found a 0.15 mm via annular ring (P1) → via rule raised, re-routed, re-verified |
| `fab-export` | [`hardware/fab/`](hardware/fab/): `blink_Gerber.zip`, `blink_BOM.xlsx` (+`.tsv`), `blink_CPL.xlsx` (+`.tsv`), [`FABRICATION.md`](hardware/fab/FABRICATION.md) | order parameters, Extended part declared |
| `fab-verify` | [`.pcb3d/evidence/verify-report.json`](.pcb3d/evidence/verify-report.json) + per-gate JSON | `ok: true` — bom, cpl, gerber, netlist, jlc_lint, fab_package, board, cross_check, enclosure |
| `board-interface` | [`enclosure/board.json`](enclosure/board.json), [`hardware/exports/blink.step`](hardware/exports/blink.step) | outline mm, 4 holes, 5 components, J1 on the bottom edge, stack-up |
| `enclosure-design` | [`enclosure/design.yaml`](enclosure/design.yaml), [`enclosure/build/`](enclosure/build/) | box_lid 35 × 25 × 14.5 mm + lid 3.6 mm; USB-C cutout, 4 standoffs, feet, "blink" text |
| `enclosure-verify` | [`enclosure/checks/fit.json`](enclosure/checks/fit.json), [`enclosure/checks/mesh.json`](enclosure/checks/mesh.json), [`renders/`](enclosure/build/renders/) | 0 mm³ interference with the real PCB STEP, min clearance 0.675 mm, 4/4 holes aligned, watertight |
| `print-package` | [`enclosure/PRINT.md`](enclosure/PRINT.md) | orientation, supports, material, screws |

![PCB](hardware/exports/pcb.png)

## Key numbers (from the evidence files)

| Item | Value | Source |
|---|---|---|
| Board | 29.997 × 19.99 mm, 2 layers, 1.6 mm | `gerber.json`, `board.json` |
| Min trace | 0.254 mm (10 mil) | `gerber.json` |
| Annular rings | vias 0.254 mm (0.8/0.3 mm) · USB-C shell slots 0.30 mm (JLC min 0.18, recommended 0.25) | `gerber.json → annular_rings` |
| Drills | 0.305 mm vias ×3, 0.6 mm slots ×4, 0.7 mm NPTH ×2, 3.2 mm NPTH mounting ×4 | `gerber.json` |
| Copper to edge | ≥ 0.406 mm (GND pour on both layers, 23 / 17 regions) | `gerber.json` |
| Parts | D1 C2286, R1/R2 C23186, R3 C21190 (Basic) · J1 C2765186 (Extended) | `bom.json` |
| Nets | GND(7) VBUS(3) CC1(2) CC2(2) LED_A(2) | `netlist.json` |
| Enclosure | body 35.0 × 25.0 × 14.5 mm (4.38 cm³), lid 3.6 mm (1.69 cm³) | `manifest.json` |
| Fit | interference 0.0 mm³, clearance 0.675 mm, holes 0.000 mm off | `fit.json` |

## Reproduce it

The EDA project is in [`hardware/eda/blink/`](hardware/eda/blink/). With LCEDA Pro installed and the
kit initialised in this folder (`pcb3d init --here --force` from a clone of pcb3d-agent), re-run the
gates without touching the design:

```bash
node .pcb3d/kit/tools/lceda/lceda.mjs pcb drc --out .pcb3d/evidence/pcb-drc.json      # opens a headless session
node .pcb3d/kit/tools/lceda/lceda.mjs close
node cli/index.mjs verify                                                            # 9 gates via uv
```

Or rebuild the enclosure from `board.json` + `design.yaml`:

```bash
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_fit.py --board enclosure/board.json --pcb-step hardware/exports/blink.step --parts enclosure/build/*.step --manifest enclosure/build/manifest.json --design enclosure/design.yaml --rules .pcb3d/kit/rules/fdm-defaults.yaml --out enclosure/checks/fit.json
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/render.py enclosure/build/*.stl --out enclosure/build/renders
```

`node cli/index.mjs status` shows all twelve stages as `passed` (see `.pcb3d/state.json`).
