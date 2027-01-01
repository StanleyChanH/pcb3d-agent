---
description: Independent adversarial review of the schematic or PCB with P0/P1/P2 findings written to docs/review/
argument-hint: [schematic|pcb|all]
---

Load the `design-review` skill and review: $ARGUMENTS

1. Review the artifacts against the acceptance criteria in `docs/spec.md` — not against the author agent's claims. Re-run `sch drc` / `pcb drc` yourself for fresh evidence.
2. Classify findings P0 (must fix before gate), P1 (fix before fab), P2 (nice to have); every finding cites a file, coordinate or net.
3. Write the report to `docs/review/schematic-review.md` or `docs/review/pcb-review.md`.
4. P0 findings block the gate: record it with `pcb3d gate <stage> --failed --reason "<P0 summary>"` until they are fixed.
5. You are the gate, not a rubber stamp — do not pass a stage to be polite.
