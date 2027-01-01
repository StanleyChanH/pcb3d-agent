# Report Template (评审报告模板)

Write to `docs/review/<stage>-review.md` where `<stage>` ∈ `schematic`,
`pcb` (repo convention: `schematic-review.md`, `pcb-review.md`). Use this
structure verbatim. Keep findings atomic — one row per finding.

```markdown
# <Stage> Review — <project name>

- Reviewer: <fresh session id / "independent session"> (did NOT author the design)
- Date: <UTC date>
- Design under review: <hardware/eda path>, <git or save state if available>
- Review scope: <schematic | pcb>
- Related reports: docs/review/<other-stage>-review.md

## Termination criteria (written BEFORE the review started)

1. PASS iff: netlist_check exit 0 AND my regenerated sch-drc.json shows zero
   error findings AND every checklist item in
   references/schematic-review-checklist.md is answered.   <!-- pcb: pcb-drc.json zero errors
        AND jlc_lint ok:true AND pcb checklist answered AND widths/vias re-derived -->
2. FAIL iff any P0 exists.
3. BLOCKED iff a required evidence file cannot be produced (listed below).

## Evidence (files I generated/read myself)

| File | Command that produced it | Result |
|---|---|---|
| .pcb3d/evidence/sch-drc.json | lceda.mjs sch drc --out … | {ok, findings: n errors / m warnings} |
| hardware/exports/netlist.net | lceda.mjs sch netlist --out … | exported |
| verify-report (netlist gate) | netlist_check.py --netlist … --expect docs/spec-nets.json | {ok, missing_nets: [], …} |
| .pcb3d/evidence/pcb-drc.json | lceda.mjs pcb drc --out … | {ok, …} |
| jlc_lint output | jlc_lint.py --board-json … --drc … --rules … | {ok, violations: []} |

## Re-derived numbers

| Item | Author claim | My computation (tool + inputs) | Verdict |
|---|---|---|---|
| 3V3 worst-case current | 350 mA | datasheet X + budget table = 356 mA | OK |
| 5V0→MCU trace width | 0.30 mm | trace_width.py --current 1.0 → 0.3004 mm | FAIL/P1 |

## Findings

| ID | Severity | Area | Finding | Evidence anchor | Required action |
|---|---|---|---|---|---|
| R-001 | P0 | schematic | EN net has no pull-up; MCU may float in reset | U1 pin EN (sch pins), netlist net EN = [SW1.1] only | author adds 10k pull-up per recipe reset-boot-buttons |
| R-002 | P1 | pcb | GND pour neck 0.25 mm between J1 and U1 regions | pcb.png + coordinates x,y | widen or bridge with 2 vias |

## Accepted findings / waivers

| ID | Severity | Justification | Accepted by |
|---|---|---|---|
| R-005 | P2 | silkscreen text 0.9 mm on bottom only, hand assembly | reviewer + author |

## Checklist coverage

- references/<checklist>.md: A ☑ B ☑ C ☑ D ☐ (reason) …
  (any unchecked box must have a reason here)

## Verdict

**pass | fail | blocked** — one line of justification.

Next step: <stage gate / author fixes then re-review of deltas + ripple>.
```

## Rules for filling it

- Severity per `references/drc-triage.md`. P0 = must fix before proceeding.
- Every evidence anchor: designator, pin, net, coordinate, or file path —
  specific enough that the author can reproduce the finding in one minute.
- "My computation" column must name the tool and its `--inputs` (the JSON
  `inputs` block) — never a bare number.
- If evidence was missing, the verdict is `blocked`, never `fail` — you cannot
  fail a design you could not observe.
- Never edit an accepted waiver after the report is signed; write a new review.
