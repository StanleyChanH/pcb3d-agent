---
description: Enclosure stages — board.json interface, parametric design.yaml, build123d build, fit/mesh checks
argument-hint: [optional style, e.g. "clamshell with heat-set inserts"]
---

Load the `board-interface` and `enclosure-design` skills: $ARGUMENTS

1. Generate `enclosure/board.json` from the PCB (`lceda.mjs board-json --out enclosure/board.json`) and validate it (`tools/enclosure/validate_board.py`); gate `board-interface`.
2. Write `enclosure/design.yaml` (style, wall, clearances, mounting, cutouts) and build with `tools/enclosure/build.py`.
3. Run `check_fit.py` and `check_mesh.py`; a failed check is a gate failure, not a warning.
4. Gate in order — `board-interface` → `enclosure-design` → `enclosure-verify` — each with its evidence files under `enclosure/checks/` or `.pcb3d/evidence/`.
