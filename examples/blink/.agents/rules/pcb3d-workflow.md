---
trigger: always_on
---

# pcb3d workflow rule (always on)

This project is a pcb3d-agent hardware project: a stage-gated pipeline in which you design a
PCB in LCEDA/EasyEDA Pro (scripted via `node .pcb3d/kit/tools/lceda/lceda.mjs …`) and a matching
3D-printed enclosure, with machine-checkable evidence for every gate.

For ANY hardware, schematic, PCB, fab or enclosure task:

1. Load and follow the `hw-workflow` skill. Work one stage at a time in the fixed order:
   spec → schematic → schematic-review → pcb-placement → pcb-routing → pcb-drc → fab-export →
   fab-verify → board-interface → enclosure-design → enclosure-verify → print-package.
2. Never skip a gate. Advance stages only with `pcb3d gate <stage> --passed --evidence <files>`;
   a skip requires `--skipped --reason "why"`. Check progress with `pcb3d status`.
3. Every claim needs an evidence file under `.pcb3d/evidence/` (or a generated artifact on disk).
4. `ok:true` from the EDA CLI only means "the code ran" — it is not design success. Validate with
   DRC, netlist, BOM and the verify tools before claiming anything works.
5. Never close EDA sessions the user opened. Never order, pay for, or submit a fabrication order.
   Never hand-edit `.eprj3` files while the editor has them open.
6. Ask the user before any destructive action (deletions, rewrites, `--force`, `--prune`).
