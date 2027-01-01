# Schematic Acceptance (原理图验收)

The gate that ends the `schematic` stage. Nothing here is optional.

## 1. DRC — run it, read it, classify it

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch drc --out .pcb3d/evidence/sch-drc.json
```

The tool writes a verbose, classified findings file. Classification:

| Finding | Class | Action |
|---|---|---|
| `SHOWDANDLING` (net with a single pin) | warning | acceptable ONLY for intentional stubs: a pin that joins another net later, a test point, a header pin awaiting its counterpart. Every other single-pin net is a wiring failure — find the missing wire. Record every accepted stub in `docs/spec-nets.json` notes |
| `MISSDEVICE` / `MISSFOOTPRINT` | error | re-run `sch place` with the same device (heals binding), re-run DRC |
| duplicate designators | error | fix before anything else — they corrupt the netlist |
| unconnected pin / wire-to-nowhere | error | fix; do not "solve" by deleting the wire silently |
| pin-to-pin short (two nets at one point) | error | usually a wire endpoint that landed on the wrong pin coordinate |

Zero error-class findings is the pass condition. Warnings must be individually
explained in the acceptance notes, not waved through.

## 2. Netlist proof — `docs/spec-nets.json`

Export and check:

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch netlist --out hardware/exports/netlist.net
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/netlist_check.py \
    --netlist hardware/exports/netlist.net --expect docs/spec-nets.json
```

### `docs/spec-nets.json` format (consumed by `tools/verify/netlist_check.py`)

```json
{
  "schema": "pcb3d/spec-nets.v1",
  "allow_extra_nets": false,
  "nets": {
    "V3V3":  ["U1-1", "C1-1", "R1-1"],
    "GND":   ["U1-2", "C1-2", "R1-2", "D1-2"],
    "USB_DP": ["J1-A5", "U1-19"],
    "MCU_UART1_TX": ["U1-21", "J2-4"]
  },
  "stub_ok": ["TP1-1"]
}
```

Rules of the format:
- `nets` maps net name → list of `DESIGNATOR-PIN` tokens written exactly as in the
  exported netlist (`R1-2`, `J1-A4B9`); tokens are unique and the order does not
  matter (the checker compares sets). The checker also accepts the legacy spellings
  `expect` for the map and `DESIGNATOR.PIN` tokens — they are normalised.
- `allow_extra_nets: false` (set it before the review) makes every undeclared net an
  error; `true` is convenient while the design is still open.
- Net names follow `references/net-naming.md` (UPPER_SNAKE).
- `stub_ok` lists pins allowed to be single-pin nets (matches DRC
  `SHOWDANDLING` exceptions).
- Derive it from the spec and the recipes you instantiated — do not generate it
  FROM the design (that would prove nothing).

### Checker output (CONTRACTS §4)

`{ok, nets, missing_nets, unexpected_nets, pin_mismatches}`:

| Field | Meaning | Pass |
|---|---|---|
| `missing_nets` | expected net absent from the design | must be `[]` |
| `unexpected_nets` | design has a net the spec never named | must be `[]` (rename or justify → update spec first) |
| `pin_mismatches` | net exists but its pin set differs from the spec | must be `[]` |

Exit code 0 = proof passed. A verbal "all nets look right" without this file
and exit code is not acceptance.

## 3. BOM snapshot

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch bom --out hardware/exports/bom.csv --csv
```

Check: every designator present, every LCSC number real (no `C99…`), every
part has a recorded `JLCPCB Part Class`.

## 4. Manual review triggers (hand this to design-review)

Request the independent review (stage `schematic-review`) when: the design has
> 20 parts, any Extended part, any interface to the outside world, or any
dissipation > 0.5 W. The reviewer works from this checklist:
`skills/design-review/references/schematic-review-checklist.md`.

## 5. Gate

```
npx pcb3d gate schematic --evidence .pcb3d/evidence/sch-drc.json --evidence hardware/exports/netlist.net
```

The CLI refuses to mark the stage passed if the evidence files are missing.
If any item fails, fix and re-run steps 1–2; do not proceed to PCB layout on a
failed schematic.

## Acceptance checklist (print this)

- [ ] `sch drc` exit ok, zero error findings, warnings explained
- [ ] `netlist_check.py` exit 0: no missing / unexpected / mismatched nets
- [ ] `docs/spec-nets.json` derived from spec + recipes, not from the design
- [ ] every net named per net-naming.md
- [ ] every VDD pin pair has decoupling (recipe `decoupling-mcu`)
- [ ] interfaces follow `references/interfaces.md` (CC 5.1k, I2C one pull-up pair, UART crossed…)
- [ ] BOM: real LCSC numbers, class recorded, packages hand-solderable
- [ ] power tree recorded in `docs/spec.md` with calc numbers
- [ ] stage gated with evidence
