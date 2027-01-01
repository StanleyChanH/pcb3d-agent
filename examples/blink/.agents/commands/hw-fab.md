---
description: Fab stage — export Gerber/BOM/CPL/STEP/PDF, run the verify suite, prepare the order package (stops before payment)
argument-hint: [optional notes, e.g. "2-layer 1.6mm ENIG"]
---

Load the `fab-jlcpcb` skill for the `fab-export` and `fab-verify` stages: $ARGUMENTS

1. Export with `node .pcb3d/kit/tools/lceda/lceda.mjs export --what gerber,bom,cpl,step,pdf --out hardware/fab`.
2. Run `pcb3d verify` (writes `.pcb3d/evidence/verify-report.json`) and fix every error-severity finding before continuing.
3. Gate: `pcb3d gate fab-export --passed --evidence hardware/fab/…`, then `pcb3d gate fab-verify --passed --evidence .pcb3d/evidence/verify-report.json` (or let `pcb3d verify` update it).
4. HARD STOP: prepare the order package and a JLCPCB capability cross-check, then hand it to the user. Never order, upload on the user's behalf, or pay.
