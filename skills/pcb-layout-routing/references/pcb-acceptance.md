# PCB Acceptance (PCB验收)

Ends `pcb-routing` / `pcb-drc`. Evidence: `.pcb3d/evidence/pcb-drc.json`,
`hardware/exports/pcb.png`, and (at board-interface hand-off)
`enclosure/board.json`.

## 1. Native DRC

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb drc --out .pcb3d/evidence/pcb-drc.json
```

The tool runs `checkDetailed()` and writes the flat findings list plus a
boolean gate. Zero findings = pass; any finding = triage (see
`skills/design-review/references/drc-triage.md`). Known blind spot: **out-of-outline
components are NOT flagged by native DRC** — see step 2.

## 2. Independent lint (catches what native DRC cannot)

```
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/jlc_lint.py \
    --board-json enclosure/board.json --drc .pcb3d/evidence/pcb-drc.json \
    --rules .pcb3d/kit/rules/jlc-capabilities.yaml
```

Checks include: out-of-outline components, minimum drill vs profile, board
size bounds, copper-to-edge clearance. `violations[]` with
`{rule, severity, msg, data}` — all errors must be fixed before gate.

## 3. Self-check sweep (5 minutes, catches 80% of review findings)

| Check | Command / method |
|---|---|
| nothing outside outline | `pcb components` — verify every x/y inside; then jlc_lint |
| courtyard overlaps | visual pass in EDA at component layer; 0.25 mm margin |
| trace width vs current | re-run `trace_width.py` per power branch; compare to routed widths |
| via count on power rails | `vias.py --current …` vs placed vias |
| GND continuity | pours re-run after last move; no slots; stitching vias present |
| decoupling adjacency | each 100 nF within ~2 mm of its VDD pin |
| connectors at edges | `pcb components` coordinates vs outline; matches mechanical plan |
| silkscreen on pads? | none; text height ≥ 1 mm; line ≥ 0.15 mm |
| mounting holes | H1… placed, keep-out clear, positions recorded |
| screenshot for the record | `pcb screenshot --out hardware/exports/pcb.png` |

## 4. Gate

```
npx pcb3d gate pcb-routing --evidence .pcb3d/evidence/pcb-drc.json
npx pcb3d gate pcb-drc --evidence .pcb3d/evidence/pcb-drc.json
```

Then hand off to `board-interface` (board.json + STEP export) and request
independent PCB review (`skills/design-review`) when the board has > 40 parts,
any interface connector, or any finding that needed triage.

## Acceptance checklist (print this)

- [ ] `pcb-drc.json` exists, zero findings (or every finding triaged in writing)
- [ ] `jlc_lint.py` ok:true, no error-severity violations
- [ ] every component inside the outline (verified twice: pcb components + jlc_lint)
- [ ] widths/vias justified by calculator JSON (recorded in review notes)
- [ ] ground pour re-run after the last move; stitching in place
- [ ] decoupling caps at pins
- [ ] silkscreen clean; text ≥ 1 mm
- [ ] mounting holes + antenna keep-out recorded for board.json
- [ ] `pcb save` + screenshot evidence
- [ ] stage gated
