---
description: Schematic stage — place parts, wire nets, run schematic DRC and export the netlist in LCEDA/EasyEDA Pro
argument-hint: [optional focus, e.g. "power block only"]
---

Load the `schematic-design` skill (and `lceda-cli` for tool usage) and drive the `schematic` stage: $ARGUMENTS

1. Read `docs/spec.md` first; design the blocks it defines. Use the calculators in `.pcb3d/kit/tools/calc/` for part values — never guess.
2. Operate the editor only through `node .pcb3d/kit/tools/lceda/lceda.mjs …`; never hand-edit `.eprj3` files while the editor is open.
3. Exact LCSC lookups only (`part lookup`); flag pseudo part numbers instead of guessing.
4. Run `sch drc --out .pcb3d/evidence/sch-drc.json` and `sch netlist --out hardware/exports/netlist.net`; `ok:true` means "code ran", not "schematic is correct".
5. Close with `pcb3d gate schematic --passed --evidence .pcb3d/evidence/sch-drc.json --evidence hardware/exports/netlist.net`.
