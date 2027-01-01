# Specification — {{name}}

> Fill every section before closing the spec stage. The schematic stage may not start until
> this file is marked passed:
> `npx pcb3d gate spec --passed --evidence docs/spec.md`.

## Requirements

- (What the product must do. Numbered, testable statements — each one should map to an
  acceptance criterion below.)

## Blocks & interfaces

| Block | Function | Interfaces (in/out) | Key parts (candidate LCSC #) |
|---|---|---|---|

## Power budget

| Rail | Source | Estimated load | Margin |
|---|---|---|---|

## Net expectations

Expected connectivity that `netlist_check.py` will verify against `docs/spec-nets.json`
(schema `pcb3d/spec-nets.v1`, pins written exactly as in the netlist, `DESIGNATOR-PIN`):

```json
{ "schema": "pcb3d/spec-nets.v1", "allow_extra_nets": false,
  "nets": { "GND": ["U1-GND", "C1-2"], "VBUS": ["J1-A4B9", "J1-B4A9"] } }
```

- (Power nets, critical buses, and any connection that must NOT exist. Keep `allow_extra_nets: true`
  while the design is still open; set it to `false` before the review so every net is declared.)

## Mechanical constraints

- Board size / shape:
- Mounting holes (count, diameter, positions):
- Connectors and which board edge they face:
- Enclosure intent (style, wall thickness, print method):

## Acceptance criteria

- (Each criterion must map to a tool check — DRC-clean, netlist match, verify report ok — or to
  an evidence file under `.pcb3d/evidence/`.)

## Out of scope

- (Explicitly deferred so the agent does not gold-plate.)
