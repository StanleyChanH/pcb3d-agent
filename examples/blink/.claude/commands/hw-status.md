---
description: Show the pcb3d stage table, evidence health and the next actionable stage (read-only)
argument-hint: [optional stage name for details]
---

Load the `hw-workflow` skill for the stage semantics, then:

1. Run `pcb3d status` and show the stage table (status, evidence_ok, next stage) verbatim in your answer.
2. For $ARGUMENTS (or the next stage if none given): name the owning skill, the tool commands to run, and the evidence files its gate requires.
3. Warn about failed/blocked stages and stale evidence (`evidence_ok: false`) before suggesting anything else.
4. Never advance gates yourself in this command — status is read-only.
