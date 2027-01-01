---
description: PCB stage — import, board outline, placement, routing, pours and DRC in LCEDA/EasyEDA Pro
argument-hint: [optional focus, e.g. "placement review"]
---

Load the `pcb-layout-routing` skill and drive the `pcb-placement` → `pcb-routing` → `pcb-drc` stages: $ARGUMENTS

1. Import the schematic (`pcb import`), draw the outline from the mechanical constraints in `docs/spec.md`, place components (connectors on their specified edges), then route and pour.
2. All editor actions go through `node .pcb3d/kit/tools/lceda/lceda.mjs …`; save after each meaningful step (`pcb save`).
3. Run `pcb drc --out .pcb3d/evidence/pcb-drc.json`; every error must be fixed or explicitly waived by the user.
4. Gate each stage with `pcb3d gate <stage> --passed --evidence <files>`; the DRC gate evidence is `.pcb3d/evidence/pcb-drc.json`.
5. Do not advance to fab-export until `pcb-drc` is passed.
